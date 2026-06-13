"""Column factory that maps ordered YAML column specs to Data Designer configs."""

from __future__ import annotations

import inspect
import itertools
import json
from pathlib import Path
from typing import Any

import yaml

from infrastructure.nemo_data_designer.dataset_factory.config_loader import get_by_path
from infrastructure.nemo_data_designer.dataset_factory.prompt_loader import (
    load_prompt,
    resolve_path,
)


class ColumnFactory:
    def __init__(self, dd: Any, cfg: dict[str, Any], config_dir: Path) -> None:
        self.dd = dd
        self.cfg = cfg
        self.config_dir = config_dir

    def build(self, column_cfg: dict[str, Any]) -> Any:
        column_type = self.normalize_type(column_cfg.get("type"))

        if column_type == "sampler.category":
            return self.build_sampler_category(column_cfg)

        if column_type == "expression":
            return self.build_expression(column_cfg)

        if column_type == "llm.text":
            return self.build_llm_text(column_cfg)

        if column_type == "llm.judge":
            return self.build_llm_judge(column_cfg)

        raise ValueError(
            f"Unsupported column type `{column_type}` for column `{column_cfg.get('name')}`. "
            "Supported types: sampler.category, expression, llm.text, llm.judge."
        )

    @staticmethod
    def normalize_type(value: Any) -> str:
        raw = str(value or "").strip().lower().replace("_", ".").replace("-", ".")

        aliases = {
            "sampler": "sampler.category",
            "category": "sampler.category",
            "sampler.category": "sampler.category",
            "llm.text": "llm.text",
            "llmtext": "llm.text",
            "llm.text.column": "llm.text",
            "llm.judge": "llm.judge",
            "llmjudge": "llm.judge",
            "judge": "llm.judge",
            "expression": "expression",
            "expr": "expression",
        }

        return aliases.get(raw, raw)

    def build_sampler_category(self, column_cfg: dict[str, Any]) -> Any:
        name = str(column_cfg["name"])
        params = dict(column_cfg.get("params") or {})
        values = self.resolve_values(params=params)
        drop = bool(column_cfg.get("drop", False))

        if hasattr(self.dd, "SamplerType") and hasattr(self.dd, "CategorySamplerParams"):
            return self._construct(
                self.dd.SamplerColumnConfig,
                name=name,
                sampler_type=self.dd.SamplerType.CATEGORY,
                params=self._construct(
                    self.dd.CategorySamplerParams,
                    values=values,
                ),
                drop=drop,
            )

        return self._construct(
            self.dd.SamplerColumnConfig,
            name=name,
            type="category",
            values=values,
            drop=drop,
        )

    def build_expression(self, column_cfg: dict[str, Any]) -> Any:
        name = str(column_cfg["name"])

        expression = str(
            column_cfg.get("expression")
            or (column_cfg.get("params") or {}).get("expression")
            or ""
        )

        if not expression:
            raise ValueError(f"Expression column `{name}` requires `expression`.")

        cls = getattr(self.dd, "ExpressionColumnConfig", None)
        if cls is None:
            raise ValueError(
                "Installed data-designer does not expose ExpressionColumnConfig."
            )

        return self._construct(
            cls,
            name=name,
            expression=expression,
            drop=bool(column_cfg.get("drop", False)),
        )

    def build_llm_text(self, column_cfg: dict[str, Any]) -> Any:
        prompts = column_cfg.get("prompts") or {}
        model_alias = self.model_alias(column_cfg.get("model_ref", "generator"))
        trace_value = self.trace_value(column_cfg.get("trace") or {})

        return self._construct(
            self.dd.LLMTextColumnConfig,
            name=str(column_cfg["name"]),
            model_alias=model_alias,
            system_prompt=load_prompt(prompts.get("system"), self.config_dir),
            prompt=load_prompt(prompts.get("user"), self.config_dir),
            drop=bool(column_cfg.get("drop", False)),
            with_trace=trace_value,
            trace=trace_value,
        )

    def build_llm_judge(self, column_cfg: dict[str, Any]) -> Any:
        prompts = column_cfg.get("prompts") or {}
        model_alias = self.model_alias(column_cfg.get("model_ref", "judge"))
        trace_value = self.trace_value(column_cfg.get("trace") or {})
        scores = self.build_scores_for_judge(str(column_cfg["name"]), column_cfg)

        return self._construct(
            self.dd.LLMJudgeColumnConfig,
            name=str(column_cfg["name"]),
            model_alias=model_alias,
            system_prompt=load_prompt(prompts.get("system"), self.config_dir),
            prompt=load_prompt(prompts.get("user"), self.config_dir),
            scores=scores,
            drop=bool(column_cfg.get("drop", False)),
            with_trace=trace_value,
            trace=trace_value,
        )

    def resolve_values(self, params: dict[str, Any]) -> list[str]:
        if "values" in params:
            values = params["values"]

            if str(params.get("mode", "")).lower() == "weighted" or isinstance(values, dict):
                return self.expand_weighted(values)

            return self.to_string_list(values)

        values_from = params.get("values_from") or params.get("value_from")
        if values_from is not None:
            return self.resolve_values_from(values_from, params=params)

        if "value" in params:
            return [self.stringify(params["value"])]

        return [""]

    def resolve_values_from(
        self,
        values_from: Any,
        params: dict[str, Any],
    ) -> list[str]:
        if isinstance(values_from, str):
            value = get_by_path(self.cfg, values_from, default=None)
            return self.to_string_list(value)

        if not isinstance(values_from, dict):
            return self.to_string_list(values_from)

        source = str(
            values_from.get("source", values_from.get("kind", "config_path"))
        ).lower().strip()

        if source == "config_path":
            value = get_by_path(self.cfg, str(values_from.get("path", "")), default=None)

            if str(params.get("mode", "")).lower() == "weighted" or isinstance(value, dict):
                return self.expand_weighted(value)

            return self.to_string_list(value)

        if source == "jsonl":
            if any(
                key in values_from
                for key in (
                    "min_per_sample",
                    "max_per_sample",
                    "min_items",
                    "max_items",
                )
            ):
                return self.resolve_jsonl_multi(values_from)

            records = self.read_jsonl(values_from)
            field = str(values_from.get("field", "text"))
            weight_field = values_from.get("weight_field")

            weighted = (
                str(params.get("mode", "")).lower() == "weighted"
                and weight_field
            )

            values: list[str] = []

            for record in records:
                value = self.stringify(record.get(field, "")).strip()
                if not value:
                    continue

                if weighted:
                    weight = int(record.get(str(weight_field), 1) or 1)
                    values.extend([value] * max(weight, 1))
                else:
                    values.append(value)

            return values or self.to_string_list(values_from.get("fallback", ""))

        if source in {"jsonl_multi", "jsonl.multi", "constraints"}:
            return self.resolve_jsonl_multi(values_from)

        if source in {"yaml", "yml"}:
            value = self.read_yaml_values(values_from)

            if str(params.get("mode", "")).lower() == "weighted" or isinstance(value, dict):
                return self.expand_weighted(value)

            return self.to_string_list(value)

        if source == "list":
            value = values_from.get("values", [])

            if str(params.get("mode", "")).lower() == "weighted" or isinstance(value, dict):
                return self.expand_weighted(value)

            return self.to_string_list(value)

        raise ValueError(f"Unsupported values_from source: {source}")

    def resolve_jsonl_multi(self, spec: dict[str, Any]) -> list[str]:
        records = self.read_jsonl(spec)
        field = str(spec.get("field", "text"))

        items = [
            self.stringify(record.get(field, "")).strip()
            for record in records
        ]
        items = [item for item in items if item]

        fallback = str(
            spec.get("fallback", spec.get("fallback_text", "")) or ""
        ).strip()

        if not items:
            return [fallback] if fallback else [""]

        min_count = max(
            int(spec.get("min_per_sample", spec.get("min_items", 1)) or 1),
            1,
        )
        max_count = max(
            int(spec.get("max_per_sample", spec.get("max_items", min_count)) or min_count),
            min_count,
        )

        max_count = min(max_count, len(items))
        min_count = min(min_count, max_count)

        values: list[str] = []

        for size in range(min_count, max_count + 1):
            for combo in itertools.combinations(items, size):
                values.append("\n".join(f"- {item}" for item in combo))

        return values or [fallback or ""]

    def read_jsonl(self, spec: dict[str, Any]) -> list[dict[str, Any]]:
        path = resolve_path(str(spec.get("path", "")), self.config_dir)
        required = bool(spec.get("required", True))

        if not path.exists():
            if required:
                raise FileNotFoundError(f"Required JSONL values file not found: {path}")
            return []

        records: list[dict[str, Any]] = []

        with path.open("r", encoding="utf-8") as file:
            for line_number, line in enumerate(file, start=1):
                line = line.strip()
                if not line:
                    continue

                try:
                    value = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(
                        f"Invalid JSONL at {path}:{line_number}: {exc}"
                    ) from exc

                records.append(
                    value if isinstance(value, dict) else {"text": str(value)}
                )

        return records

    def read_yaml_values(self, spec: dict[str, Any]) -> Any:
        path = resolve_path(str(spec.get("path", "")), self.config_dir)

        if not path.exists():
            if bool(spec.get("required", True)):
                raise FileNotFoundError(f"YAML values file not found: {path}")
            return []

        with path.open("r", encoding="utf-8") as file:
            loaded = yaml.safe_load(file) or {}

        value_path = spec.get("field") or spec.get("key") or spec.get("path_in_file")

        if value_path:
            return get_by_path(
                loaded if isinstance(loaded, dict) else {},
                str(value_path),
                default=[],
            )

        return loaded

    def model_alias(self, model_ref: Any) -> str:
        ref = str(model_ref or "generator")

        legacy = get_by_path(self.cfg, f"model.{ref}.alias", default=None)
        if legacy:
            return str(legacy)

        models_cfg = get_by_path(self.cfg, "models.configs", default=[])

        if isinstance(models_cfg, list):
            for model in models_cfg:
                if isinstance(model, dict) and (
                    model.get("name") == ref or model.get("alias") == ref
                ):
                    return str(model.get("alias") or model.get("name"))

        return ref

    def build_scores_for_judge(
        self,
        judge_column_name: str,
        column_cfg: dict[str, Any],
    ) -> list[Any]:
        scores_cfg = column_cfg.get("scores")

        if isinstance(scores_cfg, list) and scores_cfg:
            return [
                self.build_score(item)
                for item in scores_cfg
                if isinstance(item, dict)
            ]

        scores: list[Any] = []

        for filter_cfg in (self.cfg.get("quality", {}) or {}).get("filters", []) or []:
            if not isinstance(filter_cfg, dict):
                continue

            if str(filter_cfg.get("type", "")).lower() != "judge_score":
                continue

            if str(filter_cfg.get("column", "")) != judge_column_name:
                continue

            scores.append(
                self.build_score(
                    {
                        "name": filter_cfg.get("score_name", "constraint_compliance"),
                        "pass_value": filter_cfg.get("pass_value", "PASS"),
                        "fail_value": filter_cfg.get("fail_value", "FAIL"),
                    }
                )
            )

        return scores or [
            self.build_score(
                {
                    "name": "constraint_compliance",
                    "pass_value": "PASS",
                    "fail_value": "FAIL",
                }
            )
        ]

    def build_score(self, score_cfg: dict[str, Any]) -> Any:
        name = str(
            score_cfg.get("name")
            or score_cfg.get("score_name")
            or "constraint_compliance"
        )
        pass_value = str(score_cfg.get("pass_value", "PASS"))
        fail_value = str(score_cfg.get("fail_value", "FAIL"))

        description = str(
            score_cfg.get("description", "PASS if the row is valid; FAIL otherwise.")
        )

        options = score_cfg.get("options") or {
            pass_value: "The row is valid and follows all requirements.",
            fail_value: "The row is invalid or violates one or more requirements.",
        }

        score_cls = getattr(self.dd, "Score", None) or getattr(
            self.dd,
            "LLMJudgeScoreConfig",
            None,
        )

        if score_cls is None:
            raise RuntimeError("Could not find a supported Data Designer score config class.")

        return self._construct(
            score_cls,
            name=name,
            description=description,
            options=options,
            values=[pass_value, fail_value],
        )

    @staticmethod
    def trace_value(trace_cfg: dict[str, Any]) -> Any:
        if not bool(trace_cfg.get("enabled", False)):
            return None

        value = str(trace_cfg.get("type", "all_messages")).strip().lower()
        value = value.replace("-", "_")

        if value in {"all", "allmessages", "all_messages"}:
            return "all_messages"

        if value in {"last", "lastmessage", "last_message"}:
            return "last_message"

        if value in {"none", "false", "off", "disabled"}:
            return "none"

        return value

    def expand_weighted(self, value: Any) -> list[str]:
        expanded: list[str] = []

        if isinstance(value, dict):
            for item, weight in value.items():
                expanded.extend([self.stringify(item)] * max(int(weight), 1))

        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    item_value = item.get(
                        "value",
                        item.get("name", item.get("id", item.get("text"))),
                    )
                    weight = int(item.get("weight", item.get("percentage", 1)))

                    if item_value is not None:
                        expanded.extend([self.stringify(item_value)] * max(weight, 1))
                else:
                    expanded.append(self.stringify(item))

        elif value is not None:
            expanded.append(self.stringify(value))

        return [item for item in expanded if item.strip()] or [""]

    def to_string_list(self, value: Any) -> list[str]:
        if value is None:
            return [""]

        if isinstance(value, list):
            result = [self.stringify(item) for item in value]
            return [item for item in result if item.strip()] or [""]

        if isinstance(value, dict):
            return [json.dumps(value, ensure_ascii=False)]

        return [self.stringify(value)]

    @staticmethod
    def stringify(value: Any) -> str:
        if value is None:
            return ""

        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)

        return str(value)

    @staticmethod
    def _construct(cls_or_fn: Any, **kwargs: Any) -> Any:
        try:
            signature = inspect.signature(cls_or_fn)
        except (TypeError, ValueError):
            return cls_or_fn(
                **{
                    key: value
                    for key, value in kwargs.items()
                    if value is not None
                }
            )

        parameters = signature.parameters

        accepts_kwargs = any(
            param.kind == inspect.Parameter.VAR_KEYWORD
            for param in parameters.values()
        )

        if accepts_kwargs:
            filtered_kwargs = {
                key: value
                for key, value in kwargs.items()
                if value is not None
            }
        else:
            filtered_kwargs = {
                key: value
                for key, value in kwargs.items()
                if key in parameters and value is not None
            }

        return cls_or_fn(**filtered_kwargs)