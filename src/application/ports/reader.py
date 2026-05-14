from typing import Protocol

from domain.entities.document import Document


class DocumentReader(Protocol):
    async def read(self, source: str, filename: str, source_type: str) -> Document:
        ...
