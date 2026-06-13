"""Thin NeMo Data Designer adapter backed by dataset_factory."""

from __future__ import annotations

import asyncio
import copy
from pathlib import Path
from typing import Any

from application.ports.synthetic_sft_generator_port import SyntheticSFTGeneratorPort
from domain.entities.synthetic_sft import SyntheticSFTGenerationResult, SyntheticSFTRecipe

from infrastructure.nemo_data_designer.dataset_factory import ConfigDrivenNemoDatasetGenerator


class NemoDataDesignerSFTGenerator(SyntheticSFTGeneratorPort):
    """Infrastructure implementation using NVIDIA NeMo Data Designer."""

    async def generate(self, recipe: SyntheticSFTRecipe) -> SyntheticSFTGenerationResult:
        return await asyncio.to_thread(self._generate_sync, recipe)

    def _generate_sync(self, recipe: SyntheticSFTRecipe) -> SyntheticSFTGenerationResult:
        cfg = copy.deepcopy(recipe.config)
        cfg.setdefault("name", recipe.name)

        config_dir = self._resolve_config_dir(recipe=recipe, cfg=cfg)
        result = ConfigDrivenNemoDatasetGenerator().run_config(cfg=cfg, config_dir=config_dir)

        return SyntheticSFTGenerationResult(
            dataset_name=result.dataset_name,
            generated_rows=result.generated_rows,
            valid_rows=result.valid_rows,
            rejected_rows=result.rejected_rows,
            final_jsonl_path=result.final_jsonl_path or "",
            final_csv_path=result.final_csv_path or "",
            rejected_jsonl_path=result.rejected_jsonl_path or "",
            validation_report_csv_path=result.report_csv_path or "",
        )

    def _resolve_config_dir(self, *, recipe: SyntheticSFTRecipe, cfg: dict[str, Any]) -> Path:
        runtime = cfg.get("runtime", {}) if isinstance(cfg.get("runtime"), dict) else {}

        for value in (runtime.get("config_dir"), cfg.get("config_dir"), getattr(recipe, "config_dir", None)):
            if value:
                return Path(str(value)).expanduser().resolve()

        for value in (getattr(recipe, "config_path", None), runtime.get("config_path"), cfg.get("config_path")):
            if value:
                return Path(str(value)).expanduser().resolve().parent

        return Path.cwd()
