from abc import ABC, abstractmethod
from typing import Any



class DocumentIngestorPort(ABC):
    @abstractmethod
    async def ingest(self, source: str, filename: str, source_type: str) -> dict[str, Any]:
        pass


class ChunkIngestorPort(ABC):

    @abstractmethod
    async def ingest(self,chunks: list[dict[str, Any]]) -> dict[str, Any]:
        pass


class DocumentIngestorToJSONLPort(ABC):

    @abstractmethod
    async def ingest(self,source: str,filename: str,source_type: str,output_path: str,) -> dict[str, Any]:
        pass
