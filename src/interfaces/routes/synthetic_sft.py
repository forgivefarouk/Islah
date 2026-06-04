"""FastAPI interface for synthetic SFT generation."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from loguru import logger
from pydantic import BaseModel, Field

from application.synthetic_sft_generation import GenerateSyntheticSFTUseCase
from infrastructure.config.hydra_loader import load_hydra_config
from infrastructure.nemo_data_designer import NemoDataDesignerSFTGenerator


router = APIRouter(
    prefix="/api/v1",
    tags=["Synthetic SFT"],
)


class SyntheticSFTRequest(BaseModel):
    config_name: str = "synthetic_sft_nemo_data_designer"
    overrides: list[str] = Field(default_factory=list)


@router.post("/synthetic/sft")
async def generate_synthetic_sft(request: SyntheticSFTRequest) -> dict[str, Any]:
    try:
        cfg = load_hydra_config(
            config_name=request.config_name,
            overrides=request.overrides,
        )
        use_case = GenerateSyntheticSFTUseCase(
            generator=NemoDataDesignerSFTGenerator(),
        )
        return await use_case.execute(cfg)
    except Exception as exc:
        logger.exception("Synthetic SFT generation failed")
        raise HTTPException(
            status_code=500,
            detail=f"Synthetic SFT generation failed: {exc}",
        ) from exc
