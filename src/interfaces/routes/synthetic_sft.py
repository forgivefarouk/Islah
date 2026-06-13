"""FastAPI interface for synthetic SFT generation."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, HTTPException
from loguru import logger
from pydantic import BaseModel, ConfigDict, Field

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
                    "runtime.mode=create",
                    "runtime.num_records=5",
                    "runtime.preview_records=2",
                ],
                "seed_limit": 50,
            }
        }
    )

    config_name: str = Field(
        default="synthetic_sft_nemo_data_designer",
        description="Hydra config name to load",
    )

    overrides: list[str] = Field(
        default_factory=lambda: [
            "runtime.mode=create",
            "runtime.num_records=5",
        ],
        description="Hydra overrides for synthetic SFT generation",
    )

    seed_limit: int = Field(
        default=0,
        description="Maximum Mongo chunks to export as seed. Use 0 for all chunks.",
    )


@router.post("/projects/{project_id}/synthetic/sft")
async def generate_synthetic_sft_for_project(
    project_id: str,
    request: SyntheticSFTRequest | None = Body(default=None),
) -> dict[str, Any]:
    try:
        request = request or SyntheticSFTRequest()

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