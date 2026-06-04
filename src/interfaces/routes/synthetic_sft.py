"""FastAPI interface for synthetic SFT generation."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from loguru import logger
from pydantic import BaseModel, Field, ConfigDict

from application.pipelines.run_synthetic_sft_pipeline import SyntheticSFTPipeline


router = APIRouter(
    prefix="/api/v1",
    tags=["Synthetic SFT"],
)


class SyntheticSFTRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "config_name": "synthetic_sft_nemo_data_designer",
                "overrides": [
                    "generation.mode=create",
                    "generation.num_records=50",
                    "generation.batch_size=25",
                    "validation.enabled=true",
                ],
                "seed_limit": 0,
            }
        }
    )

    config_name: str = Field(
        default="synthetic_sft_nemo_data_designer",
        description="Hydra config name to load",
    )

    overrides: list[str] = Field(
        default_factory=lambda: [
            "generation.mode=create",
            "generation.num_records=50",
            "generation.batch_size=25",
            "validation.enabled=true",
        ],
        description="Hydra overrides for synthetic SFT generation",
    )

    seed_limit: int = Field(
        default=0,
        description="Maximum Mongo chunks to use as seed. Use 0 for all chunks.",
    )


@router.post("/projects/{project_id}/synthetic/sft")
async def generate_synthetic_sft_for_project(
    project_id: str,
    request: SyntheticSFTRequest,
) -> dict[str, Any]:
    try:
        pipeline = SyntheticSFTPipeline()

        return await pipeline.run(
            project_id=project_id,
            config_name=request.config_name,
            overrides=request.overrides,
            seed_limit=request.seed_limit,
        )

    except Exception as exc:
        logger.exception(
            "Synthetic SFT generation failed for project_id={}",
            project_id,
        )

        raise HTTPException(
            status_code=500,
            detail=f"Synthetic SFT generation failed: {exc}",
        ) from exc