from loguru import logger

from domain.repositories.ports import ChunkRepository
from domain.entities.chunk import Chunk
from infrastructure.db.chunk_document import MongoChunk


class MongoChunkRepository(ChunkRepository):
    async def save_chunks(self, chunks: list[Chunk]) -> int:
        if not chunks:
            logger.warning("No chunks to save")
            return 0

        documents = [
            MongoChunk(
                document_id=chunk.document_id,
                filename=chunk.filename,
                text=chunk.text,
                chunk_index=chunk.chunk_index,
                metadata=chunk.metadata,
            )
            for chunk in chunks
        ]

        success = await MongoChunk.bulk_insert(documents)

        if not success:
            return 0

        return len(documents)