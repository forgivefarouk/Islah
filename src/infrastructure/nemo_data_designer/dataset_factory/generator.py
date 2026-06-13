"""Config-driven NeMo Data Designer generator."""

from __future__ import annotations

import inspect
import json
import os
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
from jinja2 import Environment
from loguru import logger

from infrastructure.nemo_data_designer.dataset_factory.column_factory import ColumnFactory
from infrastructure.nemo_data_designer.dataset_factory.config_loader import (
    get_by_path,
    validate_minimal_config,
)
from infrastructure.nemo_data_designer.dataset_factory.prompt_loader import load_prompt
from infrastructure.nemo_data_designer.dataset_factory.seed_loader import SeedResolver
from infrastructure.nemo_data_designer.dataset_factory.validators import build_quality_mask


@dataclass
class DatasetGenerationResult:
    dataset_name: str
    generated_rows: int
    valid_rows: int
    rejected_rows: int
    final_jsonl_path: str | None
    final_csv_path: str | None
    rejected_jsonl_path: str | None
    report_csv_path: str | None
    output_dir: str
    seed_path: str | None = None
    seed_records: int = 0
    seed_source_type: str | None = None


class ConfigDrivenNemoDatasetGenerator:
    """Run a complete dataset generation recipe from the ordered YAML shape."""

    def run_config(
        self,
        cfg: dict[str, Any],
        config_dir: Path | None = None,
    ) -> DatasetGenerationResult:
        try:
            import data_designer.config as dd
            from data_designer.interface import DataDesigner
        except ImportError as exc:
            raise RuntimeError(
                "data-designer is not installed. Install it before running generation."
            ) from exc

        validate_minimal_config(cfg)

        config_dir = (config_dir or Path.cwd()).expanduser().resolve()
        runtime_cfg = cfg.get("runtime", {}) if isinstance(cfg.get("runtime"), dict) else {}

        random.seed(int(runtime_cfg.get("random_seed", 42)))

        output_dir = self._resolve_output_dir(cfg, config_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        dataset_name = str(
            runtime_cfg.get("dataset_name")
            or cfg.get("name")
            or "synthetic_dataset"
        )

        # This debug file is written before Data Designer runs.
        # So even if prompt rendering fails inside Data Designer, you still get the templates.
        self._write_prompt_templates_debug_if_enabled(
            cfg=cfg,
            config_dir=config_dir,
            output_dir=output_dir,
        )

        data_designer = self._build_data_designer(dd, DataDesigner, cfg)

        config_builder = self._build_config_builder(
            dd=dd,
            cfg=cfg,
            config_dir=config_dir,
            output_dir=output_dir,
            dataset_name=dataset_name,
        )

        mode = str(runtime_cfg.get("mode", "create")).lower().strip()
        num_records = int(runtime_cfg.get("num_records", 100))
        preview_records = int(runtime_cfg.get("preview_records", 5))

        if mode == "preview":
            logger.info("Running NeMo Data Designer preview for {} records", preview_records)
            result = data_designer.preview(config_builder, num_records=preview_records)
        elif mode == "create":
            logger.info("Running NeMo Data Designer create for {} records", num_records)
            result = data_designer.create(
                config_builder,
                num_records=num_records,
                dataset_name=dataset_name,
            )
        else:
            raise ValueError("runtime.mode must be either `preview` or `create`.")

        df = self._to_dataframe(result)

        df = self._write_post_generation_debug_outputs(
            df=df,
            cfg=cfg,
            config_dir=config_dir,
            output_dir=output_dir,
        )

        return self._save_outputs(
            df=df,
            cfg=cfg,
            dataset_name=dataset_name,
            output_dir=output_dir,
        )

    def _build_data_designer(
        self,
        dd: Any,
        DataDesigner: Any,
        cfg: dict[str, Any],
    ) -> Any:
        providers = self._model_providers(dd, cfg)
        if providers:
            return self._construct(DataDesigner, model_providers=providers)
        return DataDesigner()

    def _build_config_builder(
        self,
        *,
        dd: Any,
        cfg: dict[str, Any],
        config_dir: Path,
        output_dir: Path,
        dataset_name: str,
    ) -> Any:
        model_configs = self._model_configs(dd, cfg)

        config_builder = self._construct(
            dd.DataDesignerConfigBuilder,
            model_configs=model_configs,
        )

        self._attach_seed_dataset(
            dd=dd,
            config_builder=config_builder,
            cfg=cfg,
            config_dir=config_dir,
            output_dir=output_dir,
            dataset_name=dataset_name,
        )

        column_factory = ColumnFactory(dd=dd, cfg=cfg, config_dir=config_dir)

        for column_cfg in cfg.get("columns", []) or []:
            if not bool(column_cfg.get("enabled", True)):
                continue
            config_builder.add_column(column_factory.build(column_cfg))

        return config_builder

    def _model_providers(self, dd: Any, cfg: dict[str, Any]) -> list[Any]:
        provider_cls = getattr(dd, "ModelProvider", None)
        if provider_cls is None:
            return []

        provider_specs: list[dict[str, Any]] = []

        legacy_provider = get_by_path(cfg, "model.provider", default=None)
        if isinstance(legacy_provider, dict):
            provider_specs.append(legacy_provider)

        modern_providers = get_by_path(cfg, "models.providers", default=[])
        if isinstance(modern_providers, list):
            provider_specs.extend(
                [item for item in modern_providers if isinstance(item, dict)]
            )

        if not provider_specs:
            provider_specs.append(
                {
                    "name": "openai",
                    "provider_type": "openai",
                }
            )

        providers: list[Any] = []

        for provider_cfg in provider_specs:
            endpoint = (
                provider_cfg.get("endpoint")
                or os.getenv("OPENAI_BASE_URL")
                or "http://localhost:11434/v1"
            )
            api_key = (
                provider_cfg.get("api_key")
                or os.getenv("OPENAI_API_KEY")
                or "unused"
            )

            providers.append(
                self._construct(
                    provider_cls,
                    name=provider_cfg.get("name") or "openai",
                    provider_type=(
                        provider_cfg.get("provider_type")
                        or provider_cfg.get("type")
                        or "openai"
                    ),
                    endpoint=endpoint,
                    api_key=api_key,
                )
            )

        return providers

    def _model_configs(self, dd: Any, cfg: dict[str, Any]) -> list[Any]:
        configs: list[Any] = []
        seen_aliases: set[str] = set()

        legacy_model = cfg.get("model") if isinstance(cfg.get("model"), dict) else {}

        for ref in ("generator", "judge"):
            model_cfg = legacy_model.get(ref) if isinstance(legacy_model.get(ref), dict) else None
            if not model_cfg:
                continue

            alias = str(model_cfg.get("alias") or ref)
            if alias in seen_aliases:
                continue

            configs.append(
                self._single_model_config(
                    dd,
                    cfg,
                    model_cfg,
                    default_alias=alias,
                )
            )
            seen_aliases.add(alias)

        modern_configs = get_by_path(cfg, "models.configs", default=[])
        if isinstance(modern_configs, list):
            for model_cfg in modern_configs:
                if not isinstance(model_cfg, dict):
                    continue

                alias = str(model_cfg.get("alias") or model_cfg.get("name") or "model")
                if alias in seen_aliases:
                    continue

                configs.append(
                    self._single_model_config(
                        dd,
                        cfg,
                        model_cfg,
                        default_alias=alias,
                    )
                )
                seen_aliases.add(alias)

        if not configs:
            raise ValueError(
                "No model configs found under model.generator/model.judge or models.configs."
            )

        return configs

    def _single_model_config(
        self,
        dd: Any,
        cfg: dict[str, Any],
        model_cfg: dict[str, Any],
        default_alias: str,
    ) -> Any:
        inference_params = self._build_inference_params(dd, model_cfg)

        return self._construct(
            dd.ModelConfig,
            alias=model_cfg.get("alias") or model_cfg.get("name") or default_alias,
            model=model_cfg.get("model_name") or model_cfg.get("model") or "gpt-oss-120b",
            provider=model_cfg.get("provider") or self._default_provider_name(cfg),
            skip_health_check=bool(model_cfg.get("skip_health_check", True)),
            inference_parameters=inference_params,
        )

    def _build_inference_params(self, dd: Any, model_cfg: dict[str, Any]) -> Any:
        params_cfg = dict(model_cfg.get("inference_parameters") or {})

        for key in (
            "temperature",
            "top_p",
            "max_tokens",
            "timeout",
            "max_parallel_requests",
        ):
            if key in model_cfg and key not in params_cfg:
                params_cfg[key] = model_cfg[key]

        params_cls = (
            getattr(dd, "ChatCompletionInferenceParams", None)
            or getattr(dd, "InferenceParameters", None)
        )

        if params_cls is None:
            return params_cfg

        return self._construct(params_cls, **params_cfg)

    def _default_provider_name(self, cfg: dict[str, Any]) -> str:
        legacy = get_by_path(cfg, "model.provider.name", default=None)
        if legacy:
            return str(legacy)

        providers = get_by_path(cfg, "models.providers", default=[])
        if isinstance(providers, list) and providers and isinstance(providers[0], dict):
            return str(providers[0].get("name") or "openai")

        return "openai"

    def _attach_seed_dataset(
        self,
        *,
        dd: Any,
        config_builder: Any,
        cfg: dict[str, Any],
        config_dir: Path,
        output_dir: Path,
        dataset_name: str,
    ) -> None:
        seed_cfg = cfg.get("seed", {}) if isinstance(cfg.get("seed"), dict) else {}

        if not bool(seed_cfg.get("enabled", True)):
            return

        seed_source = SeedResolver(cfg=cfg, config_dir=config_dir).resolve(
            seed_cfg,
            dataset_name=dataset_name,
            output_dir=output_dir,
        )

        if seed_source is None:
            return

        cfg["_resolved_seed"] = {
            "path": str(seed_source.path),
            "records": seed_source.records,
            "source_type": seed_source.source_type,
            "text_field": seed_source.text_field,
            "id_fields": seed_source.id_fields,
        }

        local_file_seed_source = self._construct(
            dd.LocalFileSeedSource,
            path=str(seed_source.path),
        )

        config_builder.with_seed_dataset(local_file_seed_source)

    def _write_prompt_templates_debug_if_enabled(
        self,
        *,
        cfg: dict[str, Any],
        config_dir: Path,
        output_dir: Path,
    ) -> None:
        debug_cfg = cfg.get("debug", {}) if isinstance(cfg.get("debug"), dict) else {}

        if not bool(debug_cfg.get("log_prompt_templates", False)):
            return

        self._write_prompt_templates_debug(
            cfg=cfg,
            config_dir=config_dir,
            output_dir=output_dir,
        )

    def _write_post_generation_debug_outputs(
        self,
        *,
        df: pd.DataFrame,
        cfg: dict[str, Any],
        config_dir: Path,
        output_dir: Path,
    ) -> pd.DataFrame:
        debug_cfg = cfg.get("debug", {}) if isinstance(cfg.get("debug"), dict) else {}

        if not debug_cfg:
            return df

        if bool(debug_cfg.get("log_rendered_prompts_before_llm", False)):
            df = self._write_rendered_prompts_debug(
                df=df,
                cfg=cfg,
                config_dir=config_dir,
                output_dir=output_dir,
                debug_cfg=debug_cfg,
            )

        if bool(debug_cfg.get("dump_prompt_traces", False)):
            self._write_prompt_traces_debug(
                df=df,
                output_dir=output_dir,
                debug_cfg=debug_cfg,
            )

        return df

    def _write_prompt_templates_debug(
        self,
        *,
        cfg: dict[str, Any],
        config_dir: Path,
        output_dir: Path,
    ) -> None:
        rows: list[dict[str, Any]] = []

        for column_cfg in cfg.get("columns", []) or []:
            if not bool(column_cfg.get("enabled", True)):
                continue

            column_type = str(column_cfg.get("type", "")).lower().strip()
            if column_type not in {"llm.text", "llm.judge"}:
                continue

            prompts = column_cfg.get("prompts") or {}

            for prompt_name in ("system", "user"):
                prompt_spec = prompts.get(prompt_name)
                if prompt_spec is None:
                    continue

                rows.append(
                    {
                        "column": column_cfg.get("name"),
                        "column_type": column_type,
                        "prompt_name": prompt_name,
                        "template": load_prompt(prompt_spec, config_dir),
                    }
                )

        path = output_dir / "prompt_templates_debug.jsonl"
        self._write_jsonl(path, rows)

        logger.info("Saved prompt templates debug file: {}", path)

    def _write_rendered_prompts_debug(
        self,
        *,
        df: pd.DataFrame,
        cfg: dict[str, Any],
        config_dir: Path,
        output_dir: Path,
        debug_cfg: dict[str, Any],
    ) -> pd.DataFrame:
        rendered_file = str(
            debug_cfg.get("rendered_prompts_jsonl")
            or "rendered_prompts_before_llm.jsonl"
        )
        rendered_path = output_dir / rendered_file

        prefix = str(debug_cfg.get("rendered_prompt_column_prefix") or "debug_prompt_")
        drop_debug_columns = bool(debug_cfg.get("drop_rendered_prompt_debug_columns", True))
        log_to_console = bool(debug_cfg.get("log_rendered_prompts_to_console", False))
        max_chars = int(debug_cfg.get("max_prompt_log_chars", 12000) or 12000)

        env = Environment(autoescape=False)

        rows: list[dict[str, Any]] = []
        debug_df = df.copy()

        llm_columns = [
            column_cfg
            for column_cfg in cfg.get("columns", []) or []
            if bool(column_cfg.get("enabled", True))
            and str(column_cfg.get("type", "")).lower().strip() in {"llm.text", "llm.judge"}
        ]

        for row_index, row in debug_df.iterrows():
            record = row.to_dict()

            for column_cfg in llm_columns:
                column_name = str(column_cfg.get("name"))
                column_type = str(column_cfg.get("type", "")).lower().strip()
                prompts = column_cfg.get("prompts") or {}

                for prompt_name in ("system", "user"):
                    prompt_spec = prompts.get(prompt_name)
                    if prompt_spec is None:
                        continue

                    template_text = load_prompt(prompt_spec, config_dir)

                    try:
                        rendered_prompt = env.from_string(template_text).render(**record)
                    except Exception as exc:
                        rendered_prompt = (
                            f"<<PROMPT_RENDER_DEBUG_FAILED: "
                            f"{type(exc).__name__}: {exc}>>"
                        )

                    rows.append(
                        {
                            "row_index": int(row_index),
                            "column": column_name,
                            "column_type": column_type,
                            "prompt_name": prompt_name,
                            "rendered_prompt": rendered_prompt,
                        }
                    )

                    debug_column_name = f"{prefix}{column_name}_{prompt_name}"
                    debug_df.loc[row_index, debug_column_name] = rendered_prompt

                    if log_to_console:
                        logger.info(
                            "Rendered prompt row={} column={} prompt={}:\n{}",
                            row_index,
                            column_name,
                            prompt_name,
                            rendered_prompt[:max_chars],
                        )

        self._write_jsonl(rendered_path, rows)

        logger.info("Saved rendered prompts debug file: {}", rendered_path)

        if drop_debug_columns:
            debug_columns = [
                column
                for column in debug_df.columns
                if str(column).startswith(prefix)
            ]
            return debug_df.drop(columns=debug_columns, errors="ignore")

        return debug_df

    def _write_prompt_traces_debug(
        self,
        *,
        df: pd.DataFrame,
        output_dir: Path,
        debug_cfg: dict[str, Any],
    ) -> None:
        traces_file = str(debug_cfg.get("prompt_traces_jsonl") or "prompt_traces_debug.jsonl")
        raw_traces_file = str(
            debug_cfg.get("prompt_traces_raw_jsonl")
            or "prompt_traces_raw_debug.jsonl"
        )

        traces_path = output_dir / traces_file
        raw_traces_path = output_dir / raw_traces_file

        trace_columns = [
            column
            for column in df.columns
            if "trace" in str(column).lower()
            or "message" in str(column).lower()
            or "prompt" in str(column).lower()
        ]

        trace_rows: list[dict[str, Any]] = []
        raw_rows: list[dict[str, Any]] = []

        for row_index, row in df.iterrows():
            raw_row = {
                "row_index": int(row_index),
                "trace_columns": {},
            }

            for column in trace_columns:
                value = row.get(column)
                safe_value = self._json_safe(value)

                raw_row["trace_columns"][str(column)] = safe_value

                trace_rows.append(
                    {
                        "row_index": int(row_index),
                        "column": str(column),
                        "value": safe_value,
                    }
                )

            raw_rows.append(raw_row)

        self._write_jsonl(traces_path, trace_rows)
        self._write_jsonl(raw_traces_path, raw_rows)

        logger.info("Saved prompt traces debug file: {}", traces_path)
        logger.info("Saved raw prompt traces debug file: {}", raw_traces_path)

    def _save_outputs(
        self,
        *,
        df: pd.DataFrame,
        cfg: dict[str, Any],
        dataset_name: str,
        output_dir: Path,
    ) -> DatasetGenerationResult:
        output_cfg = cfg.get("output", {}) if isinstance(cfg.get("output"), dict) else {}
        files_cfg = output_cfg.get("files", {}) if isinstance(output_cfg.get("files"), dict) else {}
        formats = [str(item).lower() for item in output_cfg.get("formats", ["jsonl", "csv"])]

        quality_cfg = cfg.get("quality", {}) if isinstance(cfg.get("quality"), dict) else {}

        valid_mask = build_quality_mask(df, quality_cfg.get("filters", []))
        valid_df = df[valid_mask].copy()
        rejected_df = df[~valid_mask].copy()

        final_columns = [
            str(item)
            for item in output_cfg.get("final_columns", ["instruction", "answer"])
        ]

        present_columns = [column for column in final_columns if column in valid_df.columns]
        missing_columns = [column for column in final_columns if column not in valid_df.columns]

        if missing_columns:
            logger.warning("Final columns missing from generated dataset: {}", missing_columns)

        final_df = (
            valid_df[present_columns].copy()
            if present_columns
            else pd.DataFrame(index=valid_df.index)
        )

        final_jsonl_path = output_dir / str(
            files_cfg.get("final_jsonl", "instruction_answer_dataset.jsonl")
        )
        final_csv_path = output_dir / str(
            files_cfg.get("final_csv", "instruction_answer_dataset.csv")
        )
        rejected_jsonl_path = output_dir / str(
            files_cfg.get("rejected_jsonl", "instruction_answer_dataset_rejected.jsonl")
        )
        report_csv_path = output_dir / str(
            files_cfg.get("report_csv", "instruction_answer_validation_report.csv")
        )

        if "jsonl" in formats:
            final_df.to_json(
                final_jsonl_path,
                orient="records",
                lines=True,
                force_ascii=False,
            )

        if "csv" in formats:
            final_df.to_csv(final_csv_path, index=False)

        rejected_df.to_json(
            rejected_jsonl_path,
            orient="records",
            lines=True,
            force_ascii=False,
        )
        df.to_csv(report_csv_path, index=False)

        resolved_seed = (
            cfg.get("_resolved_seed", {})
            if isinstance(cfg.get("_resolved_seed"), dict)
            else {}
        )

        return DatasetGenerationResult(
            dataset_name=dataset_name,
            generated_rows=len(df),
            valid_rows=len(valid_df),
            rejected_rows=len(rejected_df),
            final_jsonl_path=str(final_jsonl_path),
            final_csv_path=str(final_csv_path),
            rejected_jsonl_path=str(rejected_jsonl_path),
            report_csv_path=str(report_csv_path),
            output_dir=str(output_dir),
            seed_path=str(resolved_seed.get("path") or "") or None,
            seed_records=int(resolved_seed.get("records") or 0),
            seed_source_type=resolved_seed.get("source_type"),
        )

    def _resolve_output_dir(self, cfg: dict[str, Any], config_dir: Path) -> Path:
        runtime_cfg = cfg.get("runtime", {}) if isinstance(cfg.get("runtime"), dict) else {}

        path_text = str(
            runtime_cfg.get("output_dir")
            or get_by_path(cfg, "output.dir", default="data/generated/sft")
        )

        path = Path(path_text).expanduser()

        if path.is_absolute():
            return path

        cwd_path = Path.cwd() / path

        if cwd_path.exists() or not (config_dir / path).exists():
            return cwd_path.resolve()

        return (config_dir / path).resolve()

    @staticmethod
    def _to_dataframe(result: Any) -> pd.DataFrame:
        if isinstance(result, pd.DataFrame):
            return result

        if hasattr(result, "dataset"):
            dataset = result.dataset
            return dataset if isinstance(dataset, pd.DataFrame) else pd.DataFrame(dataset)

        if hasattr(result, "load_dataset"):
            dataset = result.load_dataset()
            return dataset if isinstance(dataset, pd.DataFrame) else pd.DataFrame(dataset)

        raise RuntimeError("Could not find dataset in Data Designer result object.")

    @staticmethod
    def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("w", encoding="utf-8") as file:
            for row in rows:
                file.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")

    @staticmethod
    def _json_safe(value: Any) -> Any:
        if value is None:
            return None

        if isinstance(value, float) and pd.isna(value):
            return None

        if isinstance(value, (str, int, float, bool, list, dict)):
            return value

        if hasattr(value, "isoformat"):
            return value.isoformat()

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