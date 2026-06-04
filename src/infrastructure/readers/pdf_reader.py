import json
from pathlib import Path
from uuid import uuid4

from loguru import logger
from pypdf import PdfReader

from application.ports.reader import DocumentReader
from domain.entities.document import Document


class PDFReader(DocumentReader):
    async def read(
        self,
        source: str,
        filename: str,
        source_type: str = "pdf",
    ) -> Document:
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
                        logger.warning("No extractable text found on page {} in {}", page_number, filename)
                except Exception as page_error:
                    logger.warning("Failed to extract text from page {} in {}: {}", page_number, filename, page_error)

            text = "\n\n".join(pages_text).strip()
            document = Document(
                project_id="unknown_project",
                filename=filename,
                text=text,
                source_type=source_type,
                metadata={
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
                project_id="unknown_project",
                filename=filename,
                text="",
                source_type=source_type,
                metadata={"reader": "pypdf", "error": str(error)},
            )

    async def read_pages(
        self,
        source: str,
        filename: str,
        document_id: str | None = None,
        source_type: str = "pdf",
    ) -> list[Document]:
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
                        logger.warning("No extractable text found on page {} in {}", page_number, filename)
                        continue

                    page_document = Document(
                        id=f"{parent_document_id}_page_{page_number}",
                        project_id="unknown_project",
                        filename=filename,
                        text=page_text,
                        source_type=source_type,
                        metadata={
                            "document_id": parent_document_id,
                            "reader": "pypdf",
                            "page": page_number,
                            "total_pages": total_pages,
                        },
                    )
                    page_documents.append(page_document)
                except Exception as page_error:
                    logger.warning("Failed to extract text from page {} in {}: {}", page_number, filename, page_error)

            logger.info("Finished reading PDF pages: {}. Extracted {} / {} pages.", filename, len(page_documents), total_pages)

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

        logger.info("Wrote {} extracted PDF page records to {}", len(page_documents), output_file)
        return str(output_file)

    def _document_to_jsonl_row(self, document: Document) -> dict:
        return {
            "id": document.id,
            "project_id": document.metadata.get("project_id"),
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
        safe_name = Path(filename).stem.lower().replace(" ", "_").replace("-", "_")
        return f"{safe_name}_{uuid4()}"
