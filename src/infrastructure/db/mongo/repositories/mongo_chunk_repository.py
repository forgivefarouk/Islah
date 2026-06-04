import hashlib

from loguru import logger

from application.ports.repositories import ChunkRepository
from domain.entities.chunk import Chunk
from infrastructure.db.mongo.models.chunk import MongoChunk


class MongoChunkRepository(ChunkRepository):
    def __init__(self, project_id: str | None = None) -> None:
        self.project_id = project_id

    async def save_chunks(
        self,
        chunks: list[Chunk],
    ) -> int:

        
        resolved_project_id = self.project_id

        if not resolved_project_id:
            raise ValueError("project_id is required to save chunks")

        if not chunks:
            logger.warning("No chunks to save for project_id={}", resolved_project_id)
            return 0

        saved_count = 0

        for chunk in chunks:
            chunk.project_id = chunk.project_id or resolved_project_id

            chunk_key = self._build_chunk_key(chunk)
            content_hash = self._build_content_hash(chunk.text)

            existing_chunk = await MongoChunk.find(
                project_id=resolved_project_id,
                chunk_key=chunk_key,
            )

            if existing_chunk:
                if existing_chunk.content_hash == content_hash:
                    logger.info(
                        "Chunk already exists and is unchanged: project={} file={} chunk={}",
                        resolved_project_id,
                        chunk.filename,
                        chunk.chunk_index,
                    )
                    continue

                logger.info(
                    "Chunk exists but changed. Overwriting: project={} file={} chunk={}",
                    resolved_project_id,
                    chunk.filename,
                    chunk.chunk_index,
                )

                existing_chunk.project_id = resolved_project_id
                existing_chunk.document_id = chunk.document_id
                existing_chunk.filename = chunk.filename
                existing_chunk.text = chunk.text
                existing_chunk.chunk_index = chunk.chunk_index
                existing_chunk.chunk_key = chunk_key
                existing_chunk.content_hash = content_hash
                existing_chunk.metadata = {
                    **chunk.metadata,
                    "project_id": resolved_project_id,
                    "status": "updated",
                }

                await existing_chunk.save()
                saved_count += 1
                continue

            mongo_chunk = MongoChunk(
                project_id=resolved_project_id,
                document_id=chunk.document_id,
                filename=chunk.filename or "unknown.jsonl",
                text=chunk.text,
                chunk_index=chunk.chunk_index,
                chunk_key=chunk_key,
                content_hash=content_hash,
                metadata={
                    **chunk.metadata,
                    "project_id": resolved_project_id,
                    "status": "created",
                },
            )

            await mongo_chunk.save()

            logger.success(
                "Saved new chunk: project={} file={} chunk={}",
                resolved_project_id,
                chunk.filename,
                chunk.chunk_index,
            )

            saved_count += 1

        return saved_count

    async def get_chunks(
        self,
        project_id: str | None = None,
    ) -> list[Chunk]:
        resolved_project_id = self.project_id

        if not resolved_project_id:
            raise ValueError("project_id is required to get chunks")

        mongo_chunks = await MongoChunk.bulk_find(
            project_id=resolved_project_id,
        )

        return [
            Chunk(
                project_id=mongo_chunk.project_id,
                document_id=mongo_chunk.document_id,
                filename=mongo_chunk.filename,
                text=mongo_chunk.text,
                chunk_index=mongo_chunk.chunk_index,
                metadata=mongo_chunk.metadata,
            )
            for mongo_chunk in mongo_chunks
        ]

    def _build_chunk_key(self, chunk: Chunk) -> str:
        return f"{chunk.project_id}:{chunk.document_id}:{chunk.chunk_index}"

    def _build_content_hash(self, text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()