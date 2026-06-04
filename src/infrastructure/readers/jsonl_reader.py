from pathlib import Path
import json

from loguru import logger
from datasets import Dataset

from domain.entities.document import Document
from application.ports.reader import DocumentReader

class JSONLReader(DocumentReader):
    async def read(
        self,
        source: str | list[str],
        filename: str | None = None,
        source_type: str = "jsonl",
    ) -> Document:
        """
        Read one JSONL file, multiple JSONL files, or a directory of JSONL files
        as one Document.

        This combines all JSONL rows from all files into one text field.
        """

        sources = self._normalize_sources(source)

        display_filename = filename or self._build_display_filename(sources)

        logger.info("Reading JSONL document(s): {}", display_filename)

        try:
            records = self._read_jsonl_records(sources)

            texts: list[str] = []

            for record in records:
                text = record.get("text", "").strip()
                if text:
                    texts.append(text)

            full_text = "\n\n".join(texts).strip()

            document = Document(
                filename=display_filename,
                text=full_text,
                source_type=source_type,
                metadata={
                    "reader": "jsonl",
                    "total_files": len(sources),
                    "total_records": len(records),
                },
            )

            if document.is_empty():
                logger.warning("JSONL document(s) have no text: {}", display_filename)

            logger.info("Finished reading JSONL document(s): {}", display_filename)
            return document

        except Exception as error:
            logger.error(
                "Failed to read JSONL document(s) {}: {}",
                display_filename,
                error,
            )

            return Document(
                filename=display_filename,
                text="",
                source_type=source_type,
                metadata={
                    "reader": "jsonl",
                    "error": str(error),
                },
            )

    async def read_pages(
        self,
        source: str | list[str],
        filename: str | None = None,
        source_type: str = "jsonl",
    ) -> list[Document]:
        """
        Read one JSONL file, multiple JSONL files, or a directory of JSONL files.

        Each JSONL row becomes one Document object.
        """

        sources = self._normalize_sources(source)

        display_filename = filename or self._build_display_filename(sources)

        logger.info("Reading JSONL record(s): {}", display_filename)

        documents: list[Document] = []

        try:
            records = self._read_jsonl_records(sources)

            for index, record in enumerate(records, start=1):
                try:
                    text = record.get("text", "").strip()

                    if not text:
                        logger.warning(
                            "No text found in JSONL record {} in {}",
                            index,
                            display_filename,
                        )
                        continue

                    metadata = record.get("metadata", {}) or {}

                    document_id = record.get("document_id")
                    page = record.get("page")

                    document = Document(
                        id=record.get("id"),
                        filename=record.get("filename", display_filename),
                        text=text,
                        source_type=record.get("source_type", source_type),
                        metadata={
                            "document_id": document_id,
                            "page": page,
                            **metadata,
                        },
                    )

                    documents.append(document)

                except Exception as record_error:
                    logger.warning(
                        "Failed to parse JSONL record {} in {}: {}",
                        index,
                        display_filename,
                        record_error,
                    )

            logger.info(
                "Finished reading JSONL record(s): {}. Loaded {} records from {} file(s).",
                display_filename,
                len(documents),
                len(sources),
            )

        except Exception as error:
            logger.error(
                "Failed to read JSONL file(s) {}: {}",
                display_filename,
                error,
            )

        return documents

    def to_dataset(self, source: str | list[str], project_id: str | None = None) -> Dataset:
        """
        Load one JSONL file, multiple JSONL files, or a directory of JSONL files
        into one Hugging Face Dataset.
        """

        sources = self._normalize_sources(source)
        records = self._read_jsonl_records(sources)

        return Dataset.from_dict(
            {
                "id": [item.get("id") for item in records],
                "project_id": [item.get("project_id", project_id) for item in records],
                "document_id": [item.get("document_id") for item in records],
                "filename": [item.get("filename") for item in records],
                "source_type": [item.get("source_type") for item in records],
                "page": [item.get("page") for item in records],
                "text": [item.get("text", "") for item in records],
                "metadata": [item.get("metadata", {}) for item in records],
                "word_count": [
                    item.get("word_count", len(item.get("text", "").split()))
                    for item in records
                ],
            }
        )

    def _read_jsonl_records(self, source: str | list[str]) -> list[dict]:
        """
        Read one JSONL file, multiple JSONL files, or a directory of JSONL files.

        Each line must be one valid JSON object.
        """

        sources = self._normalize_sources(source)

        all_records: list[dict] = []

        for source_path in sources:
            jsonl_file = Path(source_path)

            if not jsonl_file.exists():
                raise FileNotFoundError(f"JSONL file not found: {source_path}")

            if not jsonl_file.is_file():
                raise ValueError(f"Expected JSONL file, got: {source_path}")

            logger.info("Reading JSONL file: {}", source_path)

            with jsonl_file.open("r", encoding="utf-8") as file:
                for line_number, line in enumerate(file, start=1):
                    line = line.strip()

                    if not line:
                        continue

                    try:
                        record = json.loads(line)
                        all_records.append(record)

                    except json.JSONDecodeError as error:
                        logger.warning(
                            "Invalid JSON on line {} in {}: {}",
                            line_number,
                            source_path,
                            error,
                        )

        logger.info(
            "Loaded {} total JSONL records from {} file(s)",
            len(all_records),
            len(sources),
        )

        return all_records

    def _normalize_sources(self, source: str | list[str]) -> list[str]:
        """
        Convert one file, multiple files, or a directory into a list of JSONL files.

        Supported:
        - "file.jsonl"
        - ["file1.jsonl", "file2.jsonl"]
        - "./directory_with_jsonl_files"
        - ["./dir1", "./dir2", "./file.jsonl"]
        """

        raw_sources = [source] if isinstance(source, str) else source

        jsonl_files: list[str] = []

        for item in raw_sources:
            path = Path(item)

            if not path.exists():
                raise FileNotFoundError(f"Path not found: {item}")

            if path.is_file():
                if path.suffix != ".jsonl":
                    logger.warning("Skipping non-JSONL file: {}", path)
                    continue

                jsonl_files.append(str(path))

            elif path.is_dir():
                found_files = sorted(path.glob("*.jsonl"))

                if not found_files:
                    logger.warning("No JSONL files found in directory: {}", path)

                jsonl_files.extend(str(file_path) for file_path in found_files)

            else:
                logger.warning("Skipping unsupported path: {}", path)

        if not jsonl_files:
            raise ValueError("No JSONL files found")

        return jsonl_files

    def _build_display_filename(self, sources: list[str]) -> str:
        """
        Build a readable filename for logs and Document.filename.
        """

        if len(sources) == 1:
            return Path(sources[0]).name

        return f"merged_{len(sources)}_jsonl_files"

    async def extract_to_jsonl(
        self,
        source: str | list[str],
        filename: str | None = None,
        source_type: str = "jsonl",
        output_path: str = "./output.jsonl",
        document_id: str | None = None,
    ) -> str:
        """
        Normalize one JSONL file, multiple JSONL files, or a directory of JSONL files
        into one output JSONL file.
        """

        sources = self._normalize_sources(source)

        display_filename = filename or self._build_display_filename(sources)

        logger.info("Extracting JSONL to JSONL: {}", display_filename)

        records = self._read_jsonl_records(sources)

        output_file = Path(output_path)

        # use it directly.
        if output_file.suffix.lower() != ".jsonl":
            output_file.mkdir(parents=True, exist_ok=True)
            output_file = output_file / f"{Path(display_filename).stem}.jsonl"
        else:
            output_file.parent.mkdir(parents=True, exist_ok=True)

        written_count = 0

        with output_file.open("w", encoding="utf-8") as file:
            for index, record in enumerate(records, start=1):
                text = record.get("text", "").strip()

                if not text:
                    logger.warning(
                        "Skipping JSONL record {} in {} because text is empty",
                        index,
                        display_filename,
                    )
                    continue

                row = self._record_to_jsonl_row(
                    record=record,
                    index=index,
                    display_filename=display_filename,
                    source_type=source_type,
                    document_id=document_id,
                )

                file.write(json.dumps(row, ensure_ascii=False) + "\n")
                written_count += 1

        logger.info(
            "Wrote {} normalized JSONL records to {}",
            written_count,
            output_file,
        )

        return str(output_file)


    def _record_to_jsonl_row(
        self,
        record: dict,
        index: int,
        display_filename: str,
        source_type: str,
        document_id: str | None = None,
    ) -> dict:
        """
        Convert an existing JSONL record into the standard JSONL shape.
        """

        metadata = record.get("metadata", {}) or {}

        resolved_document_id = (
            document_id
            or record.get("document_id")
            or record.get("id")
            or f"{Path(display_filename).stem}_jsonl"
        )

        resolved_id = (
            record.get("id")
            or f"{resolved_document_id}_record_{index}"
        )

        return {
            "id": resolved_id,
            "document_id": resolved_document_id,
            "filename": record.get("filename", display_filename),
            "source_type": record.get("source_type", source_type),
            "page": record.get("page"),
            "section": record.get("section"),
            "text": record.get("text", "").strip(),
            "metadata": {
                **metadata,
                "reader": "jsonl",
            },
        }