
from application.ports.repositories import ChunkRepository
from application.ports.ingestor import ChunkIngestorPort

from loguru import logger
from typing import Any
from abc import ABC, abstractmethod



class ChunkIngestor(ChunkIngestorPort):
        def __init__(
            self,
            repository: ChunkRepository,
        ) -> None:
            self.repository = repository

    
    
        async def ingest(self, chunks: list[dict[str, Any]]) -> dict[str, Any]:
            logger.info("Start ingesting {} chunks", len(chunks))
    
            try:
                saved_count = await self.repository.save_chunks(chunks)
    
                logger.success(
                    "Finished ingesting chunks → {} chunks saved",
                    saved_count,
                )
    
                return {
                    "status": "success",
                    "saved_chunks": saved_count,
                }
    
            except Exception as error:
                logger.exception("Failed ingesting chunks")
    
                return {
                    "status": "error",
                    "error": str(error),
                }