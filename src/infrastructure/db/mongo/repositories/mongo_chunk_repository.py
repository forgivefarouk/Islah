import hashlib

from loguru import logger

from application.ports.repositories import ChunkRepository
from domain.entities.chunk import Chunk
from infrastructure.db.mongo.models.chunk import MongoChunk


class MongoChunkRepository(ChunkRepository):
    async def save_chunks(self, chunks: list[Chunk]) -> int:
        if not chunks:
            logger.warning("No chunks to save")
            return 0

        saved_count = 0

        for chunk in chunks:
            chunk_key = self._build_chunk_key(chunk)
            content_hash = self._build_content_hash(chunk.text)

            existing_chunk = await MongoChunk.find(
                chunk_key=chunk_key
            )

            if existing_chunk:
                if existing_chunk.content_hash == content_hash:
                    logger.info(
                        "Chunk already exists and is unchanged: {} - chunk {}",
                        chunk.filename,
                        chunk.chunk_index,
                    )
                    continue

                logger.info(
                    "Chunk exists but changed. Overwriting: {} - chunk {}",
                    chunk.filename,
                    chunk.chunk_index,
                )

                existing_chunk.document_id = chunk.document_id
                existing_chunk.filename = chunk.filename
                existing_chunk.text = chunk.text
                existing_chunk.chunk_index = chunk.chunk_index
                existing_chunk.chunk_key = chunk_key
                existing_chunk.content_hash = content_hash
                existing_chunk.metadata = {
                    **chunk.metadata,
                    "status": "updated",
                }

                await existing_chunk.replace()
                saved_count += 1
                continue

            mongo_chunk = MongoChunk(
                document_id=chunk.document_id,
                filename=chunk.filename,
                text=chunk.text,
                chunk_index=chunk.chunk_index,
                chunk_key=chunk_key,
                content_hash=content_hash,
                metadata={
                    **chunk.metadata,
                    "status": "created",
                },
            )

            await mongo_chunk.save()

            logger.success(
                "Saved new chunk: {} - chunk {}",
                chunk.filename,
                chunk.chunk_index,
            )

            saved_count += 1

        return saved_count

    def _build_chunk_key(self, chunk: Chunk) -> str:
        return f"{chunk.document_id}:{chunk.chunk_index}"

    def _build_content_hash(self, text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()


    async def get_chunks(self) -> list[Chunk]:
        mongo_chunks = await MongoChunk.find_all().to_list()
        return [
            Chunk(
                document_id=mongo_chunk.document_id,
                filename=mongo_chunk.filename,
                text=mongo_chunk.text,
                chunk_index=mongo_chunk.chunk_index,
                metadata=mongo_chunk.metadata,
            )
            for mongo_chunk in mongo_chunks
        ]
