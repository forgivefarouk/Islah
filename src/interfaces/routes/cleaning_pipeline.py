from typing import Any

from fastapi import APIRouter, HTTPException
from loguru import logger
from omegaconf import OmegaConf
from pydantic import BaseModel, Field

from application.cleaning_pipeline import run_cleaning_pipeline
from infrastructure.config.hydra_loader import load_hydra_config
from infrastructure.readers.jsonl_reader import JSONLReader
from application.chunking import RecursiveTextChunker
from infrastructure.repositories.mongo_chunk_repository import MongoChunkRepository
from application.ingest_chunk import ChunkIngestor


router = APIRouter(
    prefix="/api/v1",
    tags=["Cleaning Pipeline"],
)


class CleaningPipelineRequest(BaseModel):
    config_name: str = "dedup_then_pipeline"
    overrides: list[str] = Field(default_factory=list)


@router.post("/cleaning_pipeline")
async def run_cleaning_pipeline_route(
    request: CleaningPipelineRequest,
) -> dict[str, Any]:
    try:
        cfg = load_hydra_config(
            config_name=request.config_name,
            overrides=request.overrides,
        )

        logger.info(
            "Loaded Hydra config:\n{}",
            OmegaConf.to_yaml(cfg),
        )

        await run_cleaning_pipeline(cfg)

        dataset = JSONLReader().to_dataset(cfg.pipeline.output_path)

        # chunk it
        _, chunks = RecursiveTextChunker(chunk_size=1024, chunk_overlap=0).chunk_dataset(dataset)

        logger.info(f"Generated {len(chunks)} chunks from cleaned dataset")

        #save chunks in database
        ingestor = ChunkIngestor(repository=MongoChunkRepository())
        await ingestor.ingest(chunks)
        
        logger.info(f"Ingested {len(chunks)} chunks into the database")

        return {
            "status": "success",
            "message": "Deduplication + cleaning pipeline finished successfully",
        }

    except Exception as exc:
        logger.exception("Deduplication + cleaning pipeline failed")

        raise HTTPException(
            status_code=500,
            detail=f"Deduplication + cleaning pipeline failed: {exc}",
        )