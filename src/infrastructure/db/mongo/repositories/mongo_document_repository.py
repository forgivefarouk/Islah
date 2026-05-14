import hashlib

from loguru import logger

from application.ports.repositories import DocumentRepository
from domain.entities.document import Document
from infrastructure.db.mongo.models.document import MongoDocument


class MongoDocumentRepository(DocumentRepository):
    async def save_document(self, document: Document) -> int:
        if not document:
            logger.warning("No document to save")
            return 0

        document_key = self._build_document_key(document)
        content_hash = self._build_content_hash(document.text)

        existing_document = await MongoDocument.find(
            document_key=document_key
        )

        if existing_document:
            if existing_document.content_hash == content_hash:
                logger.info(
                    "Document already exists and is unchanged: {}",
                    document.filename,
                )
                return 0

            logger.info(
                "Document exists but changed. Overwriting: {}",
                document.filename,
            )

            existing_document.filename = document.filename
            existing_document.text = document.text
            existing_document.source_type = document.source_type
            existing_document.document_key = document_key
            existing_document.content_hash = content_hash
            existing_document.metadata = {
                **document.metadata,
                "status": "updated",
            }

            await existing_document.replace()
            return 1

        mongo_document = MongoDocument(
            filename=document.filename,
            text=document.text,
            source_type=document.source_type,
            document_key=document_key,
            content_hash=content_hash,
            metadata={
                **document.metadata,
                "status": "created",
            },
        )

        await mongo_document.save()

        logger.success("Saved new document: {}", document.filename)

        return 1

    def _build_document_key(self, document: Document) -> str:
        return f"{document.filename}:{document.source_type}"

    def _build_content_hash(self, text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()


    async def get_documents(self) -> list[Document]:
        mongo_documents = await MongoDocument.find_all().to_list()
        return [
            Document(
                filename=md.filename,
                text=md.text,
                source_type=md.source_type,
                metadata=md.metadata,
            )
            for md in mongo_documents
        ]