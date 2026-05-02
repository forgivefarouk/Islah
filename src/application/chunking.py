from langchain_text_splitters import RecursiveCharacterTextSplitter
from loguru import logger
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
                },
            )
            for index, text in enumerate(texts)
        ]