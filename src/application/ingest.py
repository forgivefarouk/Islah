# from abc import ABC, abstractmethod
# from typing import Any

# from loguru import logger

# from domain.repositories.ports import DocumentRepository, DocumentReader
# from application.cleaning import Cleaner
# from application.chunking import Chunker


# class Ingestor(ABC):
#     @abstractmethod
#     def ingest(self, source: str, filename: str, source_type: str) -> dict[str, Any]:
#         pass


# class DocumentIngestor(Ingestor):
#     def __init__(
#         self,
#         reader: DocumentReader,
#         cleaner: Cleaner,
#         repository: DocumentRepository,
#     ) -> None:
#         self.reader = reader
#         self.cleaner = cleaner
#         self.repository = repository

#     def ingest(self, source: str, filename: str, source_type: str) -> dict[str, Any]:
#         logger.info("Start ingesting: {}", filename)

#         try:
#             document = self.reader.read(source, filename, source_type)

#             if document.is_empty():
#                 logger.warning("Document is empty: {}", filename)
#                 return {
#                     "status": "empty",
#                     "filename": filename,
#                     "source_type": source_type,
#                 }

#             cleaned_document = self.cleaner.clean(document)

#             if cleaned_document.is_empty():
#                 logger.warning("Document is empty after cleaning: {}", filename)
#                 return {
#                     "status": "empty_after_cleaning",
#                     "document_id": cleaned_document.id,
#                     "filename": filename,
#                     "source_type": source_type,
#                 }

#             saved_count = self.repository.save_document(cleaned_document)

#             logger.success(
#                 "Finished ingesting {} → {} documents saved",
#                 filename,
#                 saved_count,
#             )

#             return {
#                 "status": "success",
#                 "document_id": str(cleaned_document.id),
#                 "filename": cleaned_document.filename,
#                 "source_type": cleaned_document.source_type,
#                 "text_length": cleaned_document.text_length(),
#                 "saved_documents": saved_count,
#             }

#         except Exception as error:
#             logger.exception("Failed ingesting {}", filename)

#             return {
#                 "status": "error",
#                 "filename": filename,
#                 "source_type": source_type,
#                 "error": str(error),
#             }

#     def ingest_to_jsonl(
#         self,
#         source: str,
#         filename: str,
#         source_type: str,
#         output_path: str,
#     ) -> dict[str, Any]:
#         logger.info("Start ingesting to JSONL: {}", filename)

#         try:
#             saved_path = self.reader.extract_to_jsonl(source, filename, source_type,output_path)

#             logger.success("Finished ingesting to JSONL: {} → {}", filename, saved_path)

#             return {
#                 "status": "success",
#                 "filename": filename,
#                 "source_type": source_type,
#                 "output_path": saved_path,
#             }
#         except Exception as error:
#             logger.exception("Failed ingesting to JSONL {}", filename)

#             return {
#                 "status": "error",
#                 "filename": filename,
#                 "source_type": source_type,
#                 "error": str(error),
#             }

from abc import ABC, abstractmethod
from typing import Any
from uuid import uuid4

from loguru import logger

from domain.entities.document import Document
from domain.repositories.ports import DocumentRepository, DocumentReader


class Ingestor(ABC):
    @abstractmethod
    def ingest(self, source: str, filename: str, source_type: str) -> dict[str, Any]:
        pass

    @abstractmethod
    def ingest_to_jsonl(self,source: str,filename: str,source_type: str,output_path: str,) -> dict[str, Any]:
        pass


class DocumentIngestor(Ingestor):
    def __init__(
        self,
        reader: DocumentReader,
        repository: DocumentRepository,
    ) -> None:
        self.reader = reader
        self.repository = repository

    def ingest(self, source: str, filename: str, source_type: str) -> dict[str, Any]:
        logger.info("Start ingesting: {}", filename)

        try:
            document = self.reader.read(source, filename, source_type)

            if document.is_empty():
                logger.warning("Document is empty: {}", filename)
                return {
                    "status": "empty",
                    "filename": filename,
                    "source_type": source_type,
                }


            saved_count = self.repository.save_document(document)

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

    def ingest_to_jsonl(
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

            saved_path = self.reader.extract_to_jsonl(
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

            saved_count = self.repository.save_document(document_record)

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