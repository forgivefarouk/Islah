import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from loguru import logger

from application.ports.ingestor import DocumentIngestorToJSONLPort
from application.ports.reader import DocumentReader
from application.ports.repositories import DocumentRepository
from domain.entities.document import Document


class DocumentIngestorToJSONL(DocumentIngestorToJSONLPort):
    def __init__(
        self,
        reader: DocumentReader,
        repository: DocumentRepository,
    ) -> None:
        self.reader = reader
        self.repository = repository

    async def ingest(
        self,
        project_id: str,
        source: str,
        filename: str,
        source_type: str,
        output_path: str,
    ) -> dict[str, Any]:
        """Extract document text into project-scoped JSONL and save metadata in MongoDB."""
        logger.info("Start ingesting to JSONL: project={} filename={}", project_id, filename)

        try:
            document_id = str(uuid4())

            saved_path = await self.reader.extract_to_jsonl(
                source=source,
                filename=filename,
                output_path=output_path,
                document_id=document_id,
            )

            self._attach_project_id_to_jsonl(
                jsonl_path=saved_path,
                project_id=project_id,
            )

            document_record = Document(
                id=document_id,
                project_id=project_id,
                filename=filename,
                text="",
                source_type=source_type,
                metadata={
                    "status": "extracted",
                    "project_id": project_id,
                    "extracted_jsonl_path": saved_path,
                    "storage_type": "jsonl",
                },
            )

            saved_count = await self.repository.save_document(document_record)

            logger.success(
                "Finished ingesting to JSONL: project={} filename={} → {}",
                project_id,
                filename,
                saved_path,
            )

            return {
                "status": "success",
                "project_id": project_id,
                "document_id": document_id,
                "filename": filename,
                "source_type": source_type,
                "extracted_jsonl_path": saved_path,
                "saved_documents": saved_count,
            }

        except Exception as error:
            logger.exception("Failed ingesting to JSONL project={} filename={}", project_id, filename)
            return {
                "status": "error",
                "project_id": project_id,
                "filename": filename,
                "source_type": source_type,
                "error": str(error),
            }

    def _attach_project_id_to_jsonl(self, jsonl_path: str, project_id: str) -> None:
        """Add project_id to every extracted JSONL row.

        This avoids changing every reader signature immediately.
        Rows become usable by cleaning/chunking and later Mongo chunk ingestion.
        """
        path = Path(jsonl_path)
        rows: list[dict[str, Any]] = []

        with path.open("r", encoding="utf-8") as file:
            for line in file:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                metadata = row.get("metadata", {}) or {}
                row["project_id"] = project_id
                row["metadata"] = {
                    **metadata,
                    "project_id": project_id,
                }
                rows.append(row)

        with path.open("w", encoding="utf-8") as file:
            for row in rows:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
