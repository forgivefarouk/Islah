from typing import Protocol

from application.ports.reader import DocumentReader


class DocumentReaderFactory(Protocol):
    def is_supported(self, suffix: str) -> bool:
        ...

    def get_reader(self, suffix: str) -> tuple[DocumentReader, str]:
        ...