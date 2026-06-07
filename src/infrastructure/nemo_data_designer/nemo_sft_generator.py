"""NeMo Data Designer adapter for synthetic SFT generation."""

from __future__ import annotations

import asyncio
import itertools
import json
import random
from pathlib import Path
from typing import Any

import pandas as pd
from loguru import logger

from application.ports.synthetic_sft_generator_port import SyntheticSFTGeneratorPort
from domain.entities.synthetic_sft import (
    SyntheticSFTGenerationResult,
    SyntheticSFTRecipe,
)
from infrastructure.nemo_data_designer.prompt import PROMPT_REGISTRY


class NemoDataDesignerSFTGenerator(SyntheticSFTGeneratorPort):
    """Infrastructure implementation using NVIDIA NeMo Data Designer."""

    async def generate(
        self,
        recipe: SyntheticSFTRecipe,
    ) -> SyntheticSFTGenerationResult:
        return await asyncio.to_thread(self._generate_sync, recipe)

    def _generate_sync(
        self,
        recipe: SyntheticSFTRecipe,
    ) -> SyntheticSFTGenerationResult:
        try:
            import data_designer.config as dd
            from data_designer.interface import DataDesigner
        except ImportError as exc:
            raise RuntimeError(
                "data-designer is not installed. Install it before running synthetic generation."
            ) from exc

        cfg = recipe.config
        random.seed(int(cfg.get("generation", {}).get("random_seed", 42)))

        data_designer = self._build_data_designer(dd, DataDesigner, cfg)
        config_builder = self._build_config_builder(dd, cfg)

        mode = str(cfg.get("generation", {}).get("mode", "create"))
        dataset_name = str(cfg.get("generation", {}).get("dataset_name", recipe.name))
        num_records = int(cfg.get("generation", {}).get("num_records", 100))
        preview_records = int(cfg.get("generation", {}).get("preview_records", 5))

        if mode == "preview":
            logger.info("Running NeMo Data Designer preview for {} records", preview_records)
            result = data_designer.preview(config_builder, num_records=preview_records)
        else:
            logger.info("Running NeMo Data Designer create for {} records", num_records)
            result = data_designer.create(
                config_builder,
                num_records=num_records,
                dataset_name=dataset_name,
            )

        df = self._to_dataframe(result)
        return self._save_outputs(df=df, cfg=cfg, dataset_name=dataset_name)

    def _build_data_designer(self, dd: Any, DataDesigner: Any, cfg: dict[str, Any]) -> Any:
        provider_cfg = cfg.get("model", {}).get("provider", {})

        if hasattr(dd, "ModelProvider"):
            provider = dd.ModelProvider(
                name=provider_cfg.get("name", "ollama"),
                provider_type=provider_cfg.get("provider_type", "openai"),
                endpoint=provider_cfg.get("endpoint", "http://localhost:11434/v1"),
                api_key=provider_cfg.get("api_key", "unused"),
            )
            return DataDesigner(model_providers=[provider])

        return DataDesigner()

    def _build_config_builder(self, dd: Any, cfg: dict[str, Any]) -> Any:
        model_configs = self._build_model_configs(dd, cfg)
        config_builder = dd.DataDesignerConfigBuilder(model_configs=model_configs)

        seed_cfg = cfg.get("seed", {})
        seed_path = seed_cfg.get("path")
        if seed_path:
            seed_source = dd.LocalFileSeedSource(path=str(seed_path))
            config_builder.with_seed_dataset(seed_source)

        self._add_sampler_columns(dd, config_builder, cfg)
        self._add_llm_columns(dd, config_builder, cfg)
        self._add_validation_column(dd, config_builder, cfg)

        return config_builder

    def _build_model_configs(self, dd: Any, cfg: dict[str, Any]) -> list[Any]:
        provider_name = cfg.get("model", {}).get("provider", {}).get("name", "ollama")
        generator_cfg = cfg.get("model", {}).get("generator", {})
        judge_cfg = cfg.get("model", {}).get("judge", generator_cfg)

        def build_model(model_cfg: dict[str, Any]) -> Any:
            return dd.ModelConfig(
                alias=model_cfg.get("alias", "local-model"),
                model=model_cfg.get("model_name", model_cfg.get("model", "gpt-oss:120b-cloud")),
                provider=provider_name,
                skip_health_check=bool(model_cfg.get("skip_health_check", True)),
                inference_parameters=dd.ChatCompletionInferenceParams(
                    temperature=float(model_cfg.get("temperature", 0.7)),
                    top_p=float(model_cfg.get("top_p", 0.95)),
                    max_tokens=int(model_cfg.get("max_tokens", 1024)),
                ),
            )

        models = [build_model(generator_cfg)]
        if judge_cfg.get("alias") != generator_cfg.get("alias"):
            models.append(build_model(judge_cfg))
        return models

    def _add_sampler_columns(self, dd: Any, config_builder: Any, cfg: dict[str, Any]) -> None:
        columns_cfg = cfg.get("columns", {})

        role = cfg.get("prompt", {}).get("role", "You create SFT data.")
        config_builder.add_column(
            self._category_sampler(dd, name="role", values=[role], drop=False)
        )

        personas = self._load_persona_values(cfg)
        config_builder.add_column(
            self._category_sampler(
                dd,
                name=columns_cfg.get("persona", {}).get("name", "persona"),
                values=personas,
                drop=False,
            )
        )

        task_values = self._weighted_values(
            cfg.get("prompt", {}).get("task_type", {}).get("values", {"question_answering": 100})
        )
        config_builder.add_column(
            self._category_sampler(
                dd,
                name=columns_cfg.get("task_type", {}).get("name", "task_type"),
                values=task_values,
                drop=False,
            )
        )

        difficulty_values = self._weighted_values(
            cfg.get("prompt", {}).get("difficulty", {}).get(
                "values",
                {"easy": 30, "medium": 50, "hard": 20},
            )
        )

        config_builder.add_column(
            self._category_sampler(
                dd,
                name=columns_cfg.get("difficulty", {}).get("name", "difficulty"),
                values=difficulty_values,
                drop=False,
            )
        )

        constraint_records = self._build_constraint_records(cfg)
        config_builder.add_column(
            self._category_sampler(
                dd,
                name=columns_cfg.get("constraints_text", {}).get("name", "constraints_text"),
                values=[record["text"] for record in constraint_records],
                drop=False,
            )
        )
        
        instruction_language_values = self._weighted_values(
            cfg.get("prompt", {}).get("instruction_language", {}).get(
                "values",
                {"Arabic": 50, "English": 50},
            )
        )

        config_builder.add_column(
            self._category_sampler(
                dd,
                name=columns_cfg.get("instruction_language", {}).get(
                    "name",
                    "instruction_language",
                ),
                values=instruction_language_values,
                drop=False,
            )
        )

        output_format = cfg.get("prompt", {}).get("output_format", {})
        config_builder.add_column(
            self._category_sampler(
                dd,
                name="output_format",
                values=[json.dumps(output_format, ensure_ascii=False)],
                drop=False,
            )
        )

    def _add_llm_columns(self, dd: Any, config_builder: Any, cfg: dict[str, Any]) -> None:
        columns_cfg = cfg.get("columns", {})
        generator_alias = cfg.get("model", {}).get("generator", {}).get("alias", "local-generator")

        instruction_cfg = columns_cfg.get("instruction", {})
        config_builder.add_column(
            dd.LLMTextColumnConfig(
                name=instruction_cfg.get("name", "instruction"),
                model_alias=generator_alias,
                system_prompt=PROMPT_REGISTRY[instruction_cfg.get("system_prompt_key", "instruction_system")],
                prompt=PROMPT_REGISTRY[instruction_cfg.get("prompt_key", "instruction_prompt")],
            )
        )

        answer_cfg = columns_cfg.get("answer", {})
        config_builder.add_column(
            dd.LLMTextColumnConfig(
                name=answer_cfg.get("name", "answer"),
                model_alias=generator_alias,
                system_prompt=PROMPT_REGISTRY[answer_cfg.get("system_prompt_key", "answer_system")],
                prompt=PROMPT_REGISTRY[answer_cfg.get("prompt_key", "answer_prompt")],
            )
        )

    def _add_validation_column(self, dd: Any, config_builder: Any, cfg: dict[str, Any]) -> None:
        validation_cfg = cfg.get("validation", {})
        if not validation_cfg.get("enabled", True):
            return

        judge_alias = cfg.get("model", {}).get("judge", {}).get("alias", "local-judge")
        score_name = validation_cfg.get("score_name", "constraint_compliance")
        pass_value = validation_cfg.get("pass_value", "PASS")
        fail_value = validation_cfg.get("fail_value", "FAIL")

        config_builder.add_column(
            dd.LLMJudgeColumnConfig(
                name=validation_cfg.get("name", "sft_validation"),
                model_alias=judge_alias,
                system_prompt=PROMPT_REGISTRY[validation_cfg.get("system_prompt_key", "judge_system")],
                prompt=PROMPT_REGISTRY[validation_cfg.get("prompt_key", "judge_prompt")],
                scores=[self._build_score(dd, score_name, pass_value, fail_value)],
                drop=False,
            )
        )

    def _category_sampler(self, dd: Any, name: str, values: list[str], drop: bool = False) -> Any:
        if not values:
            values = [""]

        if hasattr(dd, "SamplerType") and hasattr(dd, "CategorySamplerParams"):
            return dd.SamplerColumnConfig(
                name=name,
                sampler_type=dd.SamplerType.CATEGORY,
                params=dd.CategorySamplerParams(values=values),
                drop=drop,
            )

        return dd.SamplerColumnConfig(name=name, type="category", values=values, drop=drop)

    def _build_score(self, dd: Any, score_name: str, pass_value: str, fail_value: str) -> Any:
        if hasattr(dd, "Score"):
            return dd.Score(
                name=score_name,
                description="PASS if the SFT row is valid; FAIL otherwise.",
                options={
                    pass_value: "Instruction and answer are valid and all constraints are satisfied.",
                    fail_value: "Instruction or answer is empty, unsupported, or violates constraints.",
                },
            )

        if hasattr(dd, "LLMJudgeScoreConfig"):
            return dd.LLMJudgeScoreConfig(
                name=score_name,
                description="PASS if the SFT row is valid; FAIL otherwise.",
                values=[pass_value, fail_value],
            )

        raise RuntimeError("Could not find a supported Data Designer score config class.")

    def _load_persona_values(self, cfg: dict[str, Any]) -> list[str]:
        persona_cfg = cfg.get("prompt", {}).get("personas", {})
        mode = persona_cfg.get("mode", "none")
        if mode == "none":
            return ["general user"]
        if mode == "file":
            return self._read_jsonl_values(
                path=persona_cfg["path"],
                field=persona_cfg.get("field", "persona"),
                default=["general user"],
            )
        return [str(item) for item in persona_cfg.get("values", ["general user"])]

    def _build_constraint_records(self, cfg: dict[str, Any]) -> list[dict[str, Any]]:
        constraint_cfg = cfg.get("prompt", {}).get("constraints", {})
        mode = constraint_cfg.get("mode", "none")
        min_per_sample = int(constraint_cfg.get("min_per_sample", 0 if mode == "none" else 1))
        max_per_sample = int(constraint_cfg.get("max_per_sample", max(1, min_per_sample)))

        if mode == "none":
            return [{"ids": [], "text": "No additional constraints."}]

        raw_items = (
            self._read_jsonl_records(constraint_cfg["path"])
            if mode == "file"
            else list(constraint_cfg.get("values", []))
        )

        normalized = []
        for index, item in enumerate(raw_items):
            if isinstance(item, dict):
                normalized.append(
                    {
                        "id": str(item.get("id", f"constraint_{index}")),
                        "text": str(item.get("text", item.get("constraint", ""))).strip(),
                    }
                )
            else:
                normalized.append({"id": f"constraint_{index}", "text": str(item).strip()})

        normalized = [item for item in normalized if item["text"]]
        if not normalized:
            return [{"ids": [], "text": "No additional constraints."}]

        records: list[dict[str, Any]] = []
        max_per_sample = max(min(max_per_sample, len(normalized)), min_per_sample)
        for size in range(max(1, min_per_sample), max_per_sample + 1):
            for combo in itertools.combinations(normalized, size):
                records.append(
                    {
                        "ids": [item["id"] for item in combo],
                        "text": "\n".join(f"- {item['text']}" for item in combo),
                        "items": list(combo),
                    }
                )

        return records

    def _weighted_values(self, values: Any) -> list[str]:
        if isinstance(values, dict):
            expanded: list[str] = []
            for name, percentage in values.items():
                expanded.extend([str(name)] * max(int(percentage), 1))
            return expanded or ["question_answering"]

        if isinstance(values, list):
            expanded = []
            for item in values:
                if isinstance(item, dict):
                    name = item.get("name") or item.get("id") or item.get("task")
                    percentage = item.get("percentage", item.get("weight", 1))
                    expanded.extend([str(name)] * max(int(percentage), 1))
                else:
                    expanded.append(str(item))
            return expanded or ["question_answering"]

        return [str(values)]

    def _read_jsonl_values(self, path: str, field: str, default: list[str]) -> list[str]:
        records = self._read_jsonl_records(path)
        values = [str(record.get(field, "")).strip() for record in records if record.get(field)]
        return values or default

    def _read_jsonl_records(self, path: str) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        with Path(path).open("r", encoding="utf-8") as file:
            for line in file:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
        return records
    
    def _to_dataframe(self, results):
        """Handle both current and older Data Designer result APIs."""
        if hasattr(results, "dataset"):
            return results.dataset

        if hasattr(results, "load_dataset"):
            return results.load_dataset()

        raise RuntimeError("Could not find dataset in Data Designer results object.")

    def _save_outputs(self, df: pd.DataFrame, cfg: dict[str, Any], dataset_name: str) -> SyntheticSFTGenerationResult:
        output_cfg = cfg.get("output", {})
        output_dir = Path(output_cfg.get("dir", "data/generated/sft"))
        output_dir.mkdir(parents=True, exist_ok=True)

        instruction_col = cfg.get("columns", {}).get("instruction", {}).get("name", "instruction")
        answer_col = cfg.get("columns", {}).get("answer", {}).get("name", "answer")
        validation_col = cfg.get("validation", {}).get("name", "sft_validation")
        pass_value = cfg.get("validation", {}).get("pass_value", "PASS")

        valid_mask = (
            df.get(instruction_col, pd.Series(dtype=str)).fillna("").astype(str).str.strip().ne("")
            & df.get(answer_col, pd.Series(dtype=str)).fillna("").astype(str).str.strip().ne("")
        )

        if cfg.get("validation", {}).get("enabled", True) and validation_col in df.columns:
            valid_mask &= df[validation_col].astype(str).str.contains(str(pass_value), case=False, na=False)

        valid_df = df[valid_mask].copy()
        rejected_df = df[~valid_mask].copy()

        final_columns = cfg.get("prompt", {}).get("output_format", {}).get("fields", [instruction_col, answer_col])
        final_df = valid_df[[column for column in final_columns if column in valid_df.columns]].copy()

        final_jsonl_path = output_dir / output_cfg.get("final_jsonl", "instruction_answer_dataset.jsonl")
        final_csv_path = output_dir / output_cfg.get("final_csv", "instruction_answer_dataset.csv")
        rejected_jsonl_path = output_dir / output_cfg.get("rejected_jsonl", "instruction_answer_dataset_rejected.jsonl")
        report_csv_path = output_dir / output_cfg.get("validation_report_csv", "instruction_answer_validation_report.csv")

        final_df.to_json(final_jsonl_path, orient="records", lines=True, force_ascii=False)
        final_df.to_csv(final_csv_path, index=False)
        rejected_df.to_json(rejected_jsonl_path, orient="records", lines=True, force_ascii=False)
        df.to_csv(report_csv_path, index=False)

        return SyntheticSFTGenerationResult(
            dataset_name=dataset_name,
            generated_rows=len(df),
            valid_rows=len(valid_df),
            rejected_rows=len(rejected_df),
            final_jsonl_path=str(final_jsonl_path),
            final_csv_path=str(final_csv_path),
            rejected_jsonl_path=str(rejected_jsonl_path),
            validation_report_csv_path=str(report_csv_path),
        )
