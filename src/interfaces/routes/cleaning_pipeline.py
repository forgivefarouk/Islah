from typing import Any

from fastapi import APIRouter, HTTPException
from loguru import logger
from omegaconf import OmegaConf
from pydantic import BaseModel, Field

from application.cleaning_pipeline import run_cleaning_pipeline
from infrastructure.config.hydra_loader import load_hydra_config
from infrastructure.readers.jsonl_reader import JSONLReader
from application.chunking import RecursiveTextChunker
from infrastructure.db.mongo.repositories.mongo_chunk_repository import MongoChunkRepository
from application.ingest_chunk import ChunkIngestor
from application.pipelines.run_cleaning_pipeline import CleaningPipeline


router = APIRouter(
    prefix="/api/v1",
    tags=["Cleaning Pipeline"],
)


class CleaningPipelineRequest(BaseModel):
    config_name: str = "dedup_then_pipeline"
    overrides: list[str] = Field(default_factory=list)


@router.post("/projects/{project_id}/cleaning_pipeline")
async def run_cleaning_pipeline_route(
    project_id: str,
    request: CleaningPipelineRequest,
) -> dict[str, Any]:
    try:
        cfg = load_hydra_config(
            config_name=request.config_name,
            project_id=project_id,
            overrides=request.overrides,
        )

        logger.info(
            "Loaded Hydra config for project_id={}:\n{}",
            project_id,
            OmegaConf.to_yaml(cfg),
        )

        repository = MongoChunkRepository(project_id=project_id)

        pipeline = CleaningPipeline(
            run_cleaning_pipeline=run_cleaning_pipeline,
            reader=JSONLReader(),
            chunker=RecursiveTextChunker(chunk_size=1000, chunk_overlap=0),
            repository=repository,
            ingestor=ChunkIngestor(repository=repository),
        )

        result = await pipeline.run(
            cfg=cfg,
            project_id=project_id,
        )

        return result

    except Exception as exc:
        logger.exception(
            "Deduplication + cleaning pipeline failed for project_id={}",
            project_id,
        )
        raise HTTPException(
            status_code=500,
            detail=f"Deduplication + cleaning pipeline failed: {exc}",
        )