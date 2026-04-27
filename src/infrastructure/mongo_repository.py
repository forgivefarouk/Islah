from loguru import logger

from application.ports import ChunkRepository
from domain.chunk import Chunk
from infrastructure.db.chunk_document import ChunkDocument


class MongoChunkRepository(ChunkRepository):
    def save_chunks(self, chunks: list[Chunk]) -> int:
        if not chunks:
            logger.warning("No chunks to save")
            return 0

        documents = [
            ChunkDocument(
                document_id=chunk.document_id,
                filename=chunk.filename,
                text=chunk.text,
                chunk_index=chunk.chunk_index,
                metadata=chunk.metadata,
            )
            for chunk in chunks
        ]

        success = ChunkDocument.bulk_insert(documents)

        if not success:
            return 0

        return len(documents)