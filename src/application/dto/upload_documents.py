from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class UploadedFileInput:
    filename: str
    content: bytes


@dataclass(frozen=True)
class FileUploadResult:
    filename: str
    status: str
    message: str
    data: dict[str, Any] | None = None


@dataclass(frozen=True)
class UploadDocumentsResponse:
    total_files: int
    results: list[FileUploadResult]