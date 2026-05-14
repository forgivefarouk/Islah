from abc import ABC, abstractmethod
from typing import Any
from uuid import uuid4

from loguru import logger

from domain.entities.document import Document
from application.ports.repositories import ChunkRepository , DocumentRepository
from application.ports.ingestor import DocumentIngestorPort
from application.ports.reader import DocumentReader



class DocumentIngestor(DocumentIngestorPort):
    def __init__(
        self,
        reader: DocumentReader,
        repository: DocumentRepository,
    ) -> None:
        self.reader = reader
        self.repository = repository

    async def ingest(self, source: str, filename: str, source_type: str) -> dict[str, Any]:
        logger.info("Start ingesting: {}", filename)

        try:
            document = await self.reader.read(source, filename, source_type)

            if document.is_empty():
                logger.warning("Document is empty: {}", filename)
                return {
                    "status": "empty",
                    "filename": filename,
                    "source_type": source_type,
                }


            saved_count = await self.repository.save_document(document)

            logger.success(
                "Finished ingesting {} → {} documents saved",
                filename,
                saved_count,
            )

            return {
                "status": "success",
                "document_id": str(document.id),
                "filename": document.filename,
                "source_type": document.source_type,
                "text_length": document.text_length(),
                "saved_documents": saved_count,
            }

        except Exception as error:
            logger.exception("Failed ingesting {}", filename)

            return {
                "status": "error",
                "filename": filename,
                "source_type": source_type,
                "error": str(error),
            }

