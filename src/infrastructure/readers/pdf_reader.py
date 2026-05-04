from dataclasses import asdict
from pathlib import Path
import json

from loguru import logger
from pypdf import PdfReader

from domain.entities.document import Document
from domain.repositories.ports import DocumentReader
from uuid import uuid4

class PDFReader(DocumentReader):
    async def read(
        self,
        source: str,
        filename: str,
        source_type: str = "pdf",
    ) -> Document:
        """
        Read the full PDF as one Document.

        This is useful if you want a single domain Document object.
        For NeMo Curator, use read_pages() or extract_to_jsonl().
        """
        logger.info("Reading full PDF document: {}", filename)

        try:
            reader = PdfReader(source)
            pages_text: list[str] = []
            total_pages = len(reader.pages)

            for page_number, page in enumerate(reader.pages, start=1):
                try:
                    page_text = page.extract_text() or ""
                    page_text = page_text.strip()

                    if page_text:
                        pages_text.append(page_text)
                    else:
                        logger.warning(
                            "No extractable text found on page {} in {}",
                            page_number,
                            filename,
                        )

                except Exception as page_error:
                    logger.warning(
                        "Failed to extract text from page {} in {}: {}",
                        page_number,
                        filename,
                        page_error,
                    )

            text = "\n\n".join(pages_text).strip()

            document = Document(
                filename=filename,
                text=text,
                source_type=source_type,
                metadata={
                    "source": source,
                    "reader": "pypdf",
                    "total_pages": total_pages,
                    "extracted_pages": len(pages_text),
                },
            )

            if document.is_empty():
                logger.warning("PDF has no extractable text: {}", filename)

            logger.info("Finished reading PDF document: {}", filename)
            return document

        except Exception as error:
            logger.error("Failed to read PDF document {}: {}", filename, error)

            return Document(
                filename=filename,
                text="",
                source_type=source_type,
                metadata={
                    "source": source,
                    "reader": "pypdf",
                    "error": str(error),
                },
            )

    async def read_pages(
        self,
        source: str,
        filename: str,
        document_id: str | None = None,
        source_type: str = "pdf",
    ) -> list[Document]:
        """
        Read the PDF page by page.

        Each page becomes a Document object with:
        - id = unique page/record id
        - metadata["document_id"] = original parent document id
        - metadata["page"] = page number

        This is the recommended form before writing JSONL for NeMo Curator.
        """
        logger.info("Reading PDF pages: {}", filename)

        parent_document_id = document_id

        page_documents: list[Document] = []

        try:
            reader = PdfReader(source)
            total_pages = len(reader.pages)

            if parent_document_id is None:
                parent_document_id = self._build_document_id(filename)

            for page_number, page in enumerate(reader.pages, start=1):
                try:
                    page_text = page.extract_text() or ""
                    page_text = page_text.strip()

                    if not page_text:
                        logger.warning(
                            "No extractable text found on page {} in {}",
                            page_number,
                            filename,
                        )
                        continue

                    page_document = Document(
                        id=f"{parent_document_id}_page_{page_number}",
                        filename=filename,
                        text=page_text,
                        source_type=source_type,
                        metadata={
                            "document_id": parent_document_id,
                            "source": source,
                            "reader": "pypdf",
                            "page": page_number,
                            "total_pages": total_pages,
                        },
                    )

                    page_documents.append(page_document)

                except Exception as page_error:
                    logger.warning(
                        "Failed to extract text from page {} in {}: {}",
                        page_number,
                        filename,
                        page_error,
                    )

            logger.info(
                "Finished reading PDF pages: {}. Extracted {} / {} pages.",
                filename,
                len(page_documents),
                total_pages,
            )

        except Exception as error:
            logger.error("Failed to read PDF pages {}: {}", filename, error)

        return page_documents

    async def extract_to_jsonl(
        self,
        source: str,
        filename: str,
        source_type: str = "pdf",
        output_path: str = "./output.jsonl",
        document_id: str | None = None,
    ) -> str:
        """
        Extract PDF pages and write them directly to JSONL.

        Output row shape:

        {
            "id": "doc_123_page_1",
            "document_id": "doc_123",
            "filename": "file.pdf",
            "source_type": "pdf",
            "page": 1,
            "text": "page text..."
        }

        This JSONL file is what NeMo Curator should read.
        """
        page_documents = await self.read_pages(
            source=source,
            filename=filename,
            document_id=document_id,
            source_type="pdf",
        )

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        with output_file.open("w", encoding="utf-8") as file:
            for doc in page_documents:
                row = self._document_to_jsonl_row(doc)
                file.write(json.dumps(row, ensure_ascii=False) + "\n")

        logger.info(
            "Wrote {} extracted PDF page records to {}",
            len(page_documents),
            output_file,
        )

        return str(output_file)

    def _document_to_jsonl_row(self, document: Document) -> dict:
        """
        Convert a page-level Document to the JSONL shape expected by NeMo Curator.
        """
        return {
            "id": document.id,
            "document_id": document.metadata.get("document_id", document.id),
            "filename": document.filename,
            "source_type": document.source_type,
            "page": document.metadata.get("page"),
            "text": document.text,
            "metadata": {
                key: value
                for key, value in document.metadata.items()
                if key not in {"document_id", "page"}
            },
        }

    def _build_document_id(self, filename: str) -> str:
        """
        Creates a readable document id.
        You can replace this later with MongoDB id or job-based id.
        """
        safe_name = (
            Path(filename)
            .stem
            .lower()
            .replace(" ", "_")
            .replace("-", "_")
        )

        return f"{safe_name}_{uuid4()}"