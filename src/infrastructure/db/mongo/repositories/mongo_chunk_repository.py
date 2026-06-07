import hashlib
from typing import Any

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
            chunk.document_id = self._resolve_document_id(chunk)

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
                    "Chunk exists but changed. Updating: project={} file={} chunk={}",
                    resolved_project_id,
                    chunk.filename,
                    chunk.chunk_index,
                )

                await self._update_existing_chunk(
                    project_id=resolved_project_id,
                    chunk=chunk,
                    chunk_key=chunk_key,
                    content_hash=content_hash,
                )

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
                    **self._safe_metadata(chunk),
                    "project_id": resolved_project_id,
                    "document_id": chunk.document_id,
                    "status": "created",
                },
            )

            await mongo_chunk.save()
            saved_count += 1

        return saved_count

    async def get_chunks(
        self,
        project_id: str | None = None,
    ) -> list[Chunk]:
        resolved_project_id = project_id or self.project_id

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

    async def _update_existing_chunk(
        self,
        project_id: str,
        chunk: Chunk,
        chunk_key: str,
        content_hash: str,
    ) -> None:
        collection = MongoChunk.get_collection()

        await collection.update_one(
            {
                "project_id": project_id,
                "chunk_key": chunk_key,
            },
            {
                "$set": {
                    "project_id": project_id,
                    "document_id": chunk.document_id,
                    "filename": chunk.filename or "unknown.jsonl",
                    "text": chunk.text,
                    "chunk_index": chunk.chunk_index,
                    "chunk_key": chunk_key,
                    "content_hash": content_hash,
                    "metadata": {
                        **self._safe_metadata(chunk),
                        "project_id": project_id,
                        "document_id": chunk.document_id,
                        "status": "updated",
                    },
                }
            },
        )

    def _resolve_document_id(self, chunk: Chunk) -> str:
        metadata = self._safe_metadata(chunk)
        nested_metadata = self._nested_metadata(metadata)

        document_id = (
            metadata.get("document_id")
            or metadata.get("doc_id")
            or metadata.get("source_id")
            or nested_metadata.get("document_id")
            or nested_metadata.get("doc_id")
            or nested_metadata.get("source_id")
        )

        if document_id:
            return str(document_id)

        source_identity = (
            metadata.get("source_path")
            or metadata.get("file_path")
            or metadata.get("filepath")
            or metadata.get("path")
            or metadata.get("source_file")
            or metadata.get("filename")
            or nested_metadata.get("source_path")
            or nested_metadata.get("file_path")
            or nested_metadata.get("filepath")
            or nested_metadata.get("path")
            or nested_metadata.get("source_file")
            or nested_metadata.get("filename")
            or chunk.filename
        )

        if source_identity:
            return hashlib.sha256(str(source_identity).encode("utf-8")).hexdigest()

        if chunk.document_id:
            return str(chunk.document_id)

        return hashlib.sha256("unknown_document".encode("utf-8")).hexdigest()

    def _build_chunk_key(self, chunk: Chunk) -> str:
        metadata = self._safe_metadata(chunk)
        nested_metadata = self._nested_metadata(metadata)

        project_id = chunk.project_id or self.project_id or "unknown_project"
        document_id = chunk.document_id or self._resolve_document_id(chunk)

        page_number = (
            metadata.get("page_number")
            or metadata.get("page")
            or metadata.get("page_index")
            or nested_metadata.get("page_number")
            or nested_metadata.get("page")
            or nested_metadata.get("page_index")
            or "unknown_page"
        )

        record_id = (
            metadata.get("record_id")
            or metadata.get("row_id")
            or metadata.get("line_index")
            or metadata.get("line_number")
            or metadata.get("sample_id")
            or metadata.get("text_hash")
            or metadata.get("id")
            or nested_metadata.get("record_id")
            or nested_metadata.get("row_id")
            or nested_metadata.get("line_index")
            or nested_metadata.get("line_number")
            or nested_metadata.get("sample_id")
            or nested_metadata.get("text_hash")
            or nested_metadata.get("id")
            or self._build_content_hash(chunk.text)
        )

        chunk_index = (
            chunk.chunk_index
            if chunk.chunk_index is not None
            else metadata.get("chunk_index", "unknown_chunk")
        )

        raw_key = "|".join(
            [
                str(project_id),
                str(document_id),
                str(page_number),
                str(record_id),
                str(chunk_index),
            ]
        )

        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    def _build_content_hash(self, text: str) -> str:
        normalized_text = self._normalize_text(text)
        return hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()

    def _normalize_text(self, text: str) -> str:
        return " ".join((text or "").split())

    def _safe_metadata(self, chunk: Chunk) -> dict[str, Any]:
        return chunk.metadata or {}

    def _nested_metadata(self, metadata: dict[str, Any]) -> dict[str, Any]:
        nested_metadata = metadata.get("metadata")

        if isinstance(nested_metadata, dict):
            return nested_metadata

        return {}