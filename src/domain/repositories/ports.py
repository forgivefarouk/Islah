from typing import Protocol

from domain.entities.chunk import Chunk
from domain.entities.document import Document


class DocumentReader(Protocol):
    def read(self, source: str, filename: str, source_type: str) -> Document:
        ...


class ChunkRepository(Protocol):
    def save_chunks(self, chunks: list[Chunk]) -> int:
        ...

class DocumentRepository(Protocol):
    def save_document(self, document: Document) -> int:
        ...