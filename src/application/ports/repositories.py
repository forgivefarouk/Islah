from typing import Protocol

from domain.entities.chunk import Chunk
from domain.entities.document import Document


class ChunkRepository(Protocol):
    async def save_chunks(self, chunks: list[Chunk]) -> int:
        ...

    async def get_chunks(self, project_id: str | None = None) -> list[Chunk]:
        ...


class DocumentRepository(Protocol):
    async def save_document(self, document: Document) -> int:
        ...

    async def get_documents(self, project_id: str | None = None) -> list[Document]:
        ...



