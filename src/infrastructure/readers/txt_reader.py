from pathlib import Path
import json
from uuid import uuid4

from loguru import logger

from domain.entities.document import Document
from domain.repositories.ports import DocumentReader


class TXTReader(DocumentReader):
    async def read(
        self,
        source: str,
        filename: str,
        source_type: str = "txt",
    ) -> Document:
        """
        Read the full TXT file as one Document.
        """

        logger.info("Reading full TXT document: {}", filename)

        try:
            file_path = Path(source)

            text = file_path.read_text(encoding="utf-8").strip()

            document = Document(
                filename=filename,
                text=text,
                source_type=source_type,
                metadata={
                    "reader": "txt",
                    "encoding": "utf-8",
                },
            )

            if document.is_empty():
                logger.warning("TXT file is empty: {}", filename)

            logger.info("Finished reading TXT document: {}", filename)
            return document

        except UnicodeDecodeError:
            logger.warning("UTF-8 failed, trying latin-1 for TXT file: {}", filename)

            try:
                file_path = Path(source)
                text = file_path.read_text(encoding="latin-1").strip()

                return Document(
                    filename=filename,
                    text=text,
                    source_type=source_type,
                    metadata={
                        "reader": "txt",
                        "encoding": "latin-1",
                    },
                )

            except Exception as error:
                logger.error("Failed to read TXT document {}: {}", filename, error)

                return Document(
                    filename=filename,
                    text="",
                    source_type=source_type,
                    metadata={
                        "reader": "txt",
                        "error": str(error),
                    },
                )

        except Exception as error:
            logger.error("Failed to read TXT document {}: {}", filename, error)

            return Document(
                filename=filename,
                text="",
                source_type=source_type,
                metadata={
                    "reader": "txt",
                    "error": str(error),
                },
            )

    async def read_sections(
        self,
        source: str,
        filename: str,
        document_id: str | None = None,
        source_type: str = "txt",
    ) -> list[Document]:
        """
        Read TXT file and split it into sections.

        Each section becomes a Document object.

        This is similar to PDFReader.read_pages(),
        but TXT files do not have pages, so we split by paragraphs/sections.
        """

        logger.info("Reading TXT sections: {}", filename)

        parent_document_id = document_id or self._build_document_id(filename)
        section_documents: list[Document] = []

        try:
            file_path = Path(source)

            try:
                text = file_path.read_text(encoding="utf-8")
                encoding = "utf-8"
            except UnicodeDecodeError:
                text = file_path.read_text(encoding="latin-1")
                encoding = "latin-1"

            sections = self._split_text_into_sections(text)

            for section_number, section_text in enumerate(sections, start=1):
                section_text = section_text.strip()

                if not section_text:
                    continue

                section_document = Document(
                    id=f"{parent_document_id}_section_{section_number}",
                    filename=filename,
                    text=section_text,
                    source_type=source_type,
                    metadata={
                        "document_id": parent_document_id,
                        "reader": "txt",
                        "encoding": encoding,
                        "section": section_number,
                        "total_sections": len(sections),
                    },
                )

                section_documents.append(section_document)

            logger.info(
                "Finished reading TXT sections: {}. Extracted {} sections.",
                filename,
                len(section_documents),
            )

        except Exception as error:
            logger.error("Failed to read TXT sections {}: {}", filename, error)

        return section_documents

    async def extract_to_jsonl(
        self,
        source: str,
        filename: str,
        source_type: str = "txt",
        output_path: str = "./output.jsonl",
        document_id: str | None = None,
    ) -> str:
        """
        Extract TXT sections and write them directly to JSONL.

        Output row shape:

        {
            "id": "doc_123_section_1",
            "document_id": "doc_123",
            "filename": "file.txt",
            "source_type": "txt",
            "section": 1,
            "text": "section text..."
        }
        """

        section_documents = await self.read_sections(
            source=source,
            filename=filename,
            document_id=document_id,
            source_type="txt",
        )

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        with output_file.open("w", encoding="utf-8") as file:
            for doc in section_documents:
                row = self._document_to_jsonl_row(doc)
                file.write(json.dumps(row, ensure_ascii=False) + "\n")

        logger.info(
            "Wrote {} extracted TXT section records to {}",
            len(section_documents),
            output_file,
        )

        return str(output_file)

    def _split_text_into_sections(self, text: str) -> list[str]:
        """
        Split TXT content into sections.

        First tries paragraph splitting.
        If the file has no paragraphs, it returns the full text as one section.
        """

        text = text.strip()

        if not text:
            return []

        sections = [
            section.strip()
            for section in text.split("\n\n")
            if section.strip()
        ]

        if not sections:
            return [text]

        return sections

    def _document_to_jsonl_row(self, document: Document) -> dict:
        """
        Convert a section-level Document to JSONL shape.
        """

        return {
            "id": document.id,
            "document_id": document.metadata.get("document_id", document.id),
            "filename": document.filename,
            "source_type": document.source_type,
            "section": document.metadata.get("section"),
            "text": document.text,
            "metadata": {
                key: value
                for key, value in document.metadata.items()
                if key not in {"document_id", "section"}
            },
        }

    def _build_document_id(self, filename: str) -> str:
        """
        Creates a readable document id.
        """

        safe_name = (
            Path(filename)
            .stem
            .lower()
            .replace(" ", "_")
            .replace("-", "_")
        )

        return f"{safe_name}_{uuid4()}"