from abc import ABC, abstractmethod
from typing import Any
from uuid import uuid4

from loguru import logger

from domain.entities.document import Document
from domain.repositories.ports import DocumentRepository, DocumentReader


class Ingestor(ABC):
    @abstractmethod
    async def ingest(self, source: str, filename: str, source_type: str) -> dict[str, Any]:
        pass

    @abstractmethod
    async def ingest_to_jsonl(self,source: str,filename: str,source_type: str,output_path: str,) -> dict[str, Any]:
        pass


class DocumentIngestor(Ingestor):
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

    async def ingest_to_jsonl(
        self,
        source: str,
        filename: str,
        source_type: str,
        output_path: str,
    ) -> dict[str, Any]:
        """
        Extract document text into JSONL and save metadata/path in MongoDB.

        MongoDB stores:
            document_id
            filename
            source_type
            extracted_jsonl_path
            status

        JSONL stores:
            page/section text records for NeMo Curator.
        """
        logger.info("Start ingesting to JSONL: {}", filename)

        try:
            document_id = str(uuid4())

            saved_path = await self.reader.extract_to_jsonl(
                source=source,
                filename=filename,
                output_path=output_path,
                document_id=document_id,
            )

            document_record = Document(
                id=document_id,
                filename=filename,
                text="",  # Full text is not stored here; JSONL file contains the text.
                source_type=source_type,
                metadata={
                    "source": source,
                    "status": "extracted",
                    "extracted_jsonl_path": saved_path,
                    "storage_type": "jsonl",
                },
            )

            saved_count = await self.repository.save_document(document_record)

            logger.success(
                "Finished ingesting to JSONL: {} → {}",
                filename,
                saved_path,
            )

            return {
                "status": "success",
                "document_id": document_id,
                "filename": filename,
                "source_type": source_type,
                "extracted_jsonl_path": saved_path,
                "saved_documents": saved_count,
            }

        except Exception as error:
            logger.exception("Failed ingesting to JSONL {}", filename)

            return {
                "status": "error",
                "filename": filename,
                "source_type": source_type,
                "error": str(error),
            }