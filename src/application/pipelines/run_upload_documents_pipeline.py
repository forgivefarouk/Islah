import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from application.dto.upload_documents import (
    UploadedFileInput,
    FileUploadResult,
    UploadDocumentsResponse,
)
from application.ingest_document_to_jsonl import DocumentIngestorToJSONL
from application.ports.repositories import DocumentRepository
from application.ports.reader_factory import DocumentReaderFactory
from loguru import logger


@dataclass(frozen=True)
class UploadDocuments:
    reader_factory: DocumentReaderFactory
    document_repository: DocumentRepository
    output_dir: str = "./data/inputs"

    async def execute(
        self,
        files: list[UploadedFileInput],
    ) -> UploadDocumentsResponse:
        results: list[FileUploadResult] = []

        for uploaded_file in files:
            result = await self._process_file(uploaded_file)
            results.append(result)

        return UploadDocumentsResponse(
            total_files=len(files),
            results=results,
        )

    async def _process_file(
        self,
        uploaded_file: UploadedFileInput,
    ) -> FileUploadResult:
        original_filename = uploaded_file.filename
        file_stem = Path(original_filename).stem
        suffix = Path(original_filename).suffix.lower()

        if not self.reader_factory.is_supported(suffix):
            return FileUploadResult(
                filename=original_filename,
                status="error",
                message="Only PDF, TXT, and JSONL files are supported",
            )

        file_path: str | None = None

        try:
            file_path = self._write_temp_file(
                content=uploaded_file.content,
                suffix=suffix,
            )

            reader, source_type = self.reader_factory.get_reader(suffix)

            output_path = self._build_output_path(
                suffix=suffix,
                file_stem=file_stem,
            )

            ingestor = DocumentIngestorToJSONL(
                reader=reader,
                repository=self.document_repository,
            )

            result = await ingestor.ingest(
                source=file_path,
                filename=file_stem,
                source_type=source_type,
                output_path=output_path,
            )

            return FileUploadResult(
                filename=original_filename,
                status=result.get("status", "success"),
                message=result.get("message", "File uploaded successfully"),
                data=result,
            )

        except Exception as exc:
            return FileUploadResult(
                filename=original_filename,
                status="error",
                message=str(exc),
            )

        finally:
            if file_path and os.path.exists(file_path):
                os.remove(file_path)

    def _write_temp_file(
        self,
        content: bytes,
        suffix: str,
    ) -> str:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(content)
            return tmp.name

    def _build_output_path(
        self,
        suffix: str,
        file_stem: str,
    ) -> str:
        if suffix == ".jsonl":
            return self.output_dir

        return f"{self.output_dir}/{file_stem}.jsonl"