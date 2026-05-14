from abc import ABC, abstractmethod
from typing import Any
from datasets import Dataset


class DocumentLoaderPort(ABC):
    @abstractmethod
    async def load(self, collection_name: str) -> Dataset:
        pass


class ChunkLoaderPort(ABC):

    @abstractmethod
    async def load(self, collection_name: str) -> Dataset:
        pass

