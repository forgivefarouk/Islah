import hashlib

from loguru import logger

from application.ports.repositories import DocumentRepository
from domain.entities.document import Document
from infrastructure.db.mongo.models.document import MongoDocument


class MongoDocumentRepository(DocumentRepository):
    async def save_document(
        self,
        document: Document,
    ) -> int:
        if not document.project_id:
            raise ValueError("project_id is required before saving document")

        document_key = self._build_document_key(document)
        content_hash = self._build_content_hash(document)

        existing_document = await MongoDocument.find(
            project_id=document.project_id,
            document_key=document_key,
        )

        if existing_document:
            if existing_document.content_hash == content_hash:
                logger.info(
                    "Document already exists and is unchanged: project_id={} filename={}",
                    document.project_id,
                    document.filename,
                )
                return 0

            logger.info(
                "Document exists but changed. Updating: project_id={} filename={}",
                document.project_id,
                document.filename,
            )

            existing_document.filename = document.filename
            existing_document.text = document.text
            existing_document.source_type = document.source_type
            existing_document.document_key = document_key
            existing_document.content_hash = content_hash
            existing_document.metadata = {
                **document.metadata,
                "project_id": document.project_id,
                "status": "updated",
            }

            await existing_document.save()
            return 1

        mongo_document = MongoDocument(
            id=document.id,
            project_id=document.project_id,
            filename=document.filename,
            text=document.text,
            source_type=document.source_type,
            document_key=document_key,
            content_hash=content_hash,
            metadata={
                **document.metadata,
                "project_id": document.project_id,
                "status": "created",
            },
        )

        await mongo_document.save()

        logger.success(
            "Saved document metadata project_id={} filename={}",
            document.project_id,
            document.filename,
        )

        return 1

    def _build_document_key(self, document: Document) -> str:
        return f"{document.project_id}:{document.filename}"

    def _build_content_hash(self, document: Document) -> str:
        raw = f"{document.project_id}:{document.filename}:{document.source_type}:{document.text}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()