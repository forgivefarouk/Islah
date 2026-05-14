from abc import ABC, abstractmethod
from typing import Any
from uuid import uuid4

from loguru import logger

from domain.entities.document import Document
from application.ports.repositories import ChunkRepository , DocumentRepository
from application.ports.ingestor import DocumentIngestorToJSONLPort
from application.ports.reader import DocumentReader




class DocumentIngestorToJSONL(DocumentIngestorToJSONLPort):
    def __init__(
        self,
        reader: DocumentReader,
        repository: DocumentRepository,
    ) -> None:
        self.reader = reader
        self.repository = repository


    async def ingest(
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
                text="",
                source_type=source_type,
                metadata={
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






