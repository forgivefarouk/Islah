from langchain_text_splitters import RecursiveCharacterTextSplitter
from loguru import logger
from datasets import Dataset

from domain.entities.chunk import Chunk
from domain.entities.document import Document
from abc import ABC, abstractmethod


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
            separators=["\n\n", "\n", ".", " ", ""],
        )

    def chunk(self, document: Document) -> list[Chunk]:
        logger.info(f"Chunking document: {document.filename}")

        if document.is_empty():
            logger.warning("Document is empty, skipping chunking")
            return []

        texts = self.splitter.split_text(document.text)
        logger.info(f"Generated {len(texts)} chunks")

        return [
            Chunk(
                document_id=document.id,
                filename=document.filename,
                text=text,
                chunk_index=index,
                metadata={
                    "source_type": document.source_type,
                    "chunker": "recursive_character",
                    **(document.metadata or {}),
                },
            )
            for index, text in enumerate(texts)
        ]

    def chunk_dataset(self, dataset: Dataset) -> Dataset:
        """
        Chunk a Hugging Face Dataset and return a new Dataset of chunks.
        """
        all_chunks: list[Chunk] = []

        logger.info(f"Chunking dataset with {len(dataset)} records")

        for row_index, row in enumerate(dataset):
            try:
                document = Document(
                    id=row.get("id"),
                    filename=row.get("filename", f"record_{row_index}"),
                    text=row.get("text", ""),
                    source_type=row.get("source_type", "unknown"),
                    metadata=row.get("metadata", {}) or {},
                )

                chunks = self.chunk(document)
                all_chunks.extend(chunks)

            except Exception as error:
                logger.warning(
                    "Failed to chunk dataset row {}: {}",
                    row_index,
                    error,
                )

        logger.info(f"Generated {len(all_chunks)} total chunks from dataset")

        return Dataset.from_dict(
            {
                "id": [
                    f"{chunk.document_id}_chunk_{chunk.chunk_index}"
                    for chunk in all_chunks
                ],
                "document_id": [
                    chunk.document_id
                    for chunk in all_chunks
                ],
                "filename": [
                    chunk.filename
                    for chunk in all_chunks
                ],
                "text": [
                    chunk.text
                    for chunk in all_chunks
                ],
                "chunk_index": [
                    chunk.chunk_index
                    for chunk in all_chunks
                ],
                "metadata": [
                    chunk.metadata
                    for chunk in all_chunks
                ],
            }
        ) , all_chunks