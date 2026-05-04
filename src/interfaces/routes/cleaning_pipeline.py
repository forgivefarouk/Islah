from typing import Any

from fastapi import APIRouter, HTTPException
from omegaconf import OmegaConf
from pydantic import BaseModel, Field
from loguru import logger

from src.application.cleaning_pipeline import run_cleaning_pipeline
from src.infrastructure.config.hydra_loader import load_hydra_config


router = APIRouter(
    prefix="/api/v1",
    tags=["Cleaning Pipeline"],
)


class CleaningPipelineRequest(BaseModel):
    overrides: list[str] = Field(default_factory=list)


@router.post("/cleaning_pipeline")
async def run_cleaning_pipeline_route(
    request: CleaningPipelineRequest,
) -> dict[str, Any]:
    try:
        cfg = load_hydra_config(
            config_name="pipeline",
            overrides=request.overrides,
        )

        logger.info(
            "Loaded Hydra config:\n{}",
            OmegaConf.to_yaml(cfg),
        )

        result = await run_cleaning_pipeline(cfg)

        return {
            "status": "success",
            "message": "Cleaning pipeline finished successfully",
        }

    except Exception as exc:
        logger.exception("Cleaning pipeline failed")

        raise HTTPException(
            status_code=500,
            detail=f"Cleaning pipeline failed: {exc}",
        )