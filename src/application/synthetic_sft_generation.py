"""Application use case for generating synthetic SFT datasets."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from omegaconf import DictConfig, OmegaConf

from application.ports.synthetic_sft_generator_port import SyntheticSFTGeneratorPort
from domain.entities.synthetic_sft import SyntheticSFTRecipe


class GenerateSyntheticSFTUseCase:
    """Orchestrates synthetic SFT generation without depending on NeMo directly."""

    def __init__(self, generator: SyntheticSFTGeneratorPort) -> None:
        self.generator = generator

    async def execute(self, cfg: DictConfig) -> dict[str, Any]:
        config_dict = OmegaConf.to_container(cfg, resolve=True)
        if not isinstance(config_dict, dict):
            raise ValueError("Synthetic SFT config must resolve to a dictionary.")

        recipe = SyntheticSFTRecipe(
            name=str(config_dict.get("name", "synthetic_sft")),
            config=config_dict,
        )
        result = await self.generator.generate(recipe)
        return asdict(result)
