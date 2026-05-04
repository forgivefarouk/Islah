from typing import Protocol

from domain.entities.chunk import Chunk
from domain.entities.document import Document


class DocumentReader(Protocol):
    async def read(self, source: str, filename: str, source_type: str) -> Document:
        ...


class ChunkRepository(Protocol):
    async def save_chunks(self, chunks: list[Chunk]) -> int:
        ...

class DocumentRepository(Protocol):
    async def save_document(self, document: Document) -> int:
        ...