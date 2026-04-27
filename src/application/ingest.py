from abc import ABC, abstractmethod
from typing import Any

from loguru import logger

from application.ports import ChunkRepository, DocumentReader
from application.cleaning import Cleaner
from application.chunking import Chunker


class Ingestor(ABC):
    @abstractmethod
    def ingest(self, source: str, filename: str, source_type: str) -> dict[str, Any]:
        pass


class DocumentIngestor(Ingestor):
    def __init__(
        self,
        reader: DocumentReader,
        cleaner: Cleaner,
        chunker: Chunker,
        repository: ChunkRepository,
    ) -> None:
        self.reader = reader
        self.cleaner = cleaner
        self.chunker = chunker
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
                    "chunk_count": 0,
                    "saved_chunks": 0,
                }

            cleaned_document = self.cleaner.clean(document)

            if cleaned_document.is_empty():
                logger.warning("Document is empty after cleaning: {}", filename)
                return {
                    "status": "empty_after_cleaning",
                    "document_id": cleaned_document.id,
                    "filename": filename,
                    "source_type": source_type,
                    "chunk_count": 0,
                    "saved_chunks": 0,
                }

            chunks = self.chunker.chunk(cleaned_document)

            if not chunks:
                logger.warning("No chunks generated: {}", filename)

            saved_count = self.repository.save_chunks(chunks)

            logger.success(
                "Finished ingesting {} → {} chunks saved",
                filename,
                saved_count,
            )

            return {
                "status": "success",
                "document_id": str(cleaned_document.id),
                "filename": cleaned_document.filename,
                "source_type": cleaned_document.source_type,
                "text_length": cleaned_document.text_length(),
                "chunk_count": len(chunks),
                "saved_chunks": saved_count,
            }

        except Exception as error:
            logger.exception("Failed ingesting {}", filename)

            return {
                "status": "error",
                "filename": filename,
                "source_type": source_type,
                "error": str(error),
            }