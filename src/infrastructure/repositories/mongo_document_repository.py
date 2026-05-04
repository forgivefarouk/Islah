from loguru import logger

from domain.repositories.ports import DocumentRepository
from domain.entities.document import Document
from infrastructure.db.chunk_document import MongoDocument


class MongoDocumentRepository(DocumentRepository):
    async def save_document(self, document: Document) -> int:
        if not document:
            logger.warning("No document to save")
            return 0

        documents = [
            MongoDocument(
                filename=document.filename,
                text=document.text,
                metadata=document.metadata,
            )
        ]

        success = await MongoDocument.bulk_insert(documents)

        if not success:
            return 0

        return len(documents)