"""Application port for synthetic SFT generation."""

from __future__ import annotations

from typing import Protocol

from domain.entities.synthetic_sft import (
    SyntheticSFTGenerationResult,
    SyntheticSFTRecipe,
)


class SyntheticSFTGeneratorPort(Protocol):
    """Port implemented by infrastructure generators such as NeMo Data Designer."""

    async def generate(
        self,
        recipe: SyntheticSFTRecipe,
    ) -> SyntheticSFTGenerationResult:
        ...
