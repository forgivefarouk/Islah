from abc import ABC, abstractmethod

from datasets import Dataset
from langchain_text_splitters import RecursiveCharacterTextSplitter
from loguru import logger

from domain.entities.chunk import Chunk
from domain.entities.document import Document


class Chunker(ABC):
    @abstractmethod
    def chunk(self, document: Document) -> list[Chunk]:
        pass


class RecursiveTextChunker(Chunker):
    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
    ):
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", "."],
        )

    def chunk(self, document: Document) -> list[Chunk]:
        logger.info("Chunking document: {} project={}", document.filename, document.project_id)
        if document.is_empty():
            logger.warning("Document is empty, skipping chunking")
            return []

        texts = self.splitter.split_text(document.text)
        logger.info("Generated {} chunks", len(texts))

        return [
            Chunk(
                project_id=document.project_id,
                document_id=document.id,
                filename=document.filename,
                text=text,
                chunk_index=index,
                metadata={
                    "project_id": document.project_id,
                    "source_type": document.source_type,
                    "chunker": "recursive_character",
                    **(document.metadata or {}),
                },
            )
            for index, text in enumerate(texts) if text and len(text.split()) > 20

        ]

    def chunk_dataset(self, dataset: Dataset) -> tuple[Dataset, list[Chunk]]:
        """Chunk a Hugging Face Dataset and return a new Dataset of chunks plus domain chunks."""
        all_chunks: list[Chunk] = []
        logger.info("Chunking dataset with {} records", len(dataset))

        for row_index, row in enumerate(dataset):
            try:
                metadata = row.get("metadata", {}) or {}
                project_id = row.get("project_id") or metadata.get("project_id")
                if not project_id:
                    raise ValueError("Missing project_id in cleaned dataset row")

                document = Document(
                    id=row.get("id"),
                    project_id=project_id,
                    filename=row.get("filename", f"record_{row_index}"),
                    text=row.get("text", ""),
                    source_type=row.get("source_type", "unknown"),
                    metadata=metadata,
                )
                chunks = self.chunk(document)
                all_chunks.extend(chunks)
            except Exception as error:
                logger.warning("Failed to chunk dataset row {}: {}", row_index, error)

        logger.info("Generated {} total chunks from dataset", len(all_chunks))

        return (
            Dataset.from_dict(
                {
                    "id": [f"{chunk.document_id}_chunk_{chunk.chunk_index}" for chunk in all_chunks],
                    "project_id": [chunk.project_id for chunk in all_chunks],
                    "document_id": [chunk.document_id for chunk in all_chunks],
                    "filename": [chunk.filename for chunk in all_chunks],
                    "text": [chunk.text for chunk in all_chunks],
                    "chunk_index": [chunk.chunk_index for chunk in all_chunks],
                    "metadata": [chunk.metadata for chunk in all_chunks],
                }
            ),
            all_chunks,
        )
