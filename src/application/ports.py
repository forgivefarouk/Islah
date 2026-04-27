from typing import Protocol

from domain.chunk import Chunk
from domain.document import Document


class DocumentReader(Protocol):
    def read(self, source: str, filename: str, source_type: str) -> Document:
        ...


class ChunkRepository(Protocol):
    def save_chunks(self, chunks: list[Chunk]) -> int:
        ...