import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

from application.dto.upload_documents import (
    FileUploadResult,
    UploadedFileInput,
    UploadDocumentsResponse,
)
from application.ingest_document_to_jsonl import DocumentIngestorToJSONL
from application.ports.reader_factory import DocumentReaderFactory
from application.ports.repositories import DocumentRepository


@dataclass(frozen=True)
class UploadDocuments:
    reader_factory: DocumentReaderFactory
    document_repository: DocumentRepository

    async def execute(
        self,
        project_id: str,
        files: list[UploadedFileInput],
    ) -> UploadDocumentsResponse:
        self._validate_project_id(project_id)
        self._ensure_project_dirs(project_id)

        results: list[FileUploadResult] = []

        for uploaded_file in files:
            result = await self._process_file(project_id, uploaded_file)
            results.append(result)

        return UploadDocumentsResponse(
            total_files=len(files),
            project_id=project_id,
            results=results,
        )

    async def _process_file(
        self,
        project_id: str,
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
                project_id=project_id,
                suffix=suffix,
                file_stem=file_stem,
            )

            ingestor = DocumentIngestorToJSONL(
                reader=reader,
                repository=self.document_repository,
            )

            result = await ingestor.ingest(
                project_id=project_id,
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
            logger.exception(
                "Failed to upload file project_id={} file={}",
                project_id,
                original_filename,
            )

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
        project_id: str,
        suffix: str,
        file_stem: str,
    ) -> str:
        """
        PDF/TXT files are extracted into:
            data/inputs/{project_id}/{file_stem}.jsonl

        JSONL files can be copied/processed into:
            data/inputs/{project_id}
        """
        if suffix == ".jsonl":
            return str(self._input_dir(project_id))

        return str(self._extracted_file(project_id, file_stem))

    def _base_data_dir(self) -> Path:
        """
        Resolve project root safely from:
            src/application/pipelines/run_upload_documents_pipeline.py

        parents[3] should point to the project root:
            Islah/
        """
        project_root = Path(__file__).resolve().parents[3]
        return project_root / "data"

    def _input_dir(
        self,
        project_id: str,
    ) -> Path:
        return self._base_data_dir() / "inputs" / project_id

    def _output_dir(
        self,
        project_id: str,
    ) -> Path:
        return self._base_data_dir() / "outputs" / project_id

    def _extracted_file(
        self,
        project_id: str,
        file_stem: str,
    ) -> Path:
        return self._input_dir(project_id) / f"{file_stem}.jsonl"

    def _ensure_project_dirs(
        self,
        project_id: str,
    ) -> None:
        self._input_dir(project_id).mkdir(parents=True, exist_ok=True)
        self._output_dir(project_id).mkdir(parents=True, exist_ok=True)

    def _validate_project_id(
        self,
        project_id: str,
    ) -> None:
        if not project_id:
            raise ValueError("project_id is required")

        if not re.match(r"^[a-zA-Z0-9_-]+$", project_id):
            raise ValueError(
                "Invalid project_id. Only letters, numbers, underscore, and dash are allowed."
            )