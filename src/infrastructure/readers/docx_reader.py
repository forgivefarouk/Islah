import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4

from loguru import logger
from pypdf import PdfReader

from application.ports.reader import DocumentReader
from domain.entities.document import Document


class DOCXReader(DocumentReader):
    async def read(
        self,
        source: str,
        filename: str,
        source_type: str = "docx",
    ) -> Document:
        """
        Read the full DOCX document.

        This renders the DOCX to PDF first, then extracts text page by page,
        then joins all pages into one full document text.
        """
        logger.info("Reading full DOCX document through rendered PDF pages: {}", filename)

        try:
            page_documents = await self.read_pages(
                source=source,
                filename=filename,
                source_type=source_type,
            )

            text = "\n\n".join(doc.text for doc in page_documents).strip()

            total_pages = 0
            if page_documents:
                total_pages = page_documents[0].metadata.get("total_pages", len(page_documents))

            document = Document(
                project_id="unknown_project",
                filename=filename,
                text=text,
                source_type=source_type,
                metadata={
                    "reader": "libreoffice+pypdf",
                    "total_pages": total_pages,
                    "extracted_pages": len(page_documents),
                    "extraction_mode": "rendered_docx_pages_via_pdf",
                },
            )

            if document.is_empty():
                logger.warning("DOCX has no extractable text: {}", filename)

            logger.info("Finished reading DOCX document: {}", filename)
            return document

        except Exception as error:
            logger.error("Failed to read DOCX document {}: {}", filename, error)

            return Document(
                project_id="unknown_project",
                filename=filename,
                text="",
                source_type=source_type,
                metadata={
                    "reader": "libreoffice+pypdf",
                    "error": str(error),
                },
            )

    async def read_pages(
        self,
        source: str,
        filename: str,
        document_id: str | None = None,
        source_type: str = "docx",
    ) -> list[Document]:
        """
        Read DOCX as real rendered pages.

        DOCX does not store physical pages like PDF.
        Therefore, we first convert the DOCX to PDF using LibreOffice,
        then use pypdf to extract each rendered page.
        """
        logger.info("Reading DOCX rendered pages: {}", filename)

        parent_document_id = document_id or self._build_document_id(filename)
        page_documents: list[Document] = []

        try:
            with tempfile.TemporaryDirectory(prefix="docx_render_") as temp_dir:
                pdf_path = self._convert_docx_to_pdf(
                    source=source,
                    output_dir=temp_dir,
                )

                reader = PdfReader(str(pdf_path))
                total_pages = len(reader.pages)

                for page_number, page in enumerate(reader.pages, start=1):
                    try:
                        page_text = page.extract_text() or ""
                        page_text = page_text.strip()

                        if not page_text:
                            logger.warning(
                                "No extractable text found on rendered page {} in {}",
                                page_number,
                                filename,
                            )
                            continue

                        page_document = Document(
                            id=f"{parent_document_id}_page_{page_number}",
                            project_id="unknown_project",
                            filename=filename,
                            text=page_text,
                            source_type=source_type,
                            metadata={
                                "document_id": parent_document_id,
                                "reader": "libreoffice+pypdf",
                                "page": page_number,
                                "total_pages": total_pages,
                                "split_strategy": "rendered_docx_pages_via_pdf",
                            },
                        )

                        page_documents.append(page_document)

                    except Exception as page_error:
                        logger.warning(
                            "Failed to extract text from rendered page {} in {}: {}",
                            page_number,
                            filename,
                            page_error,
                        )

                logger.info(
                    "Finished reading DOCX rendered pages: {}. Extracted {} / {} pages.",
                    filename,
                    len(page_documents),
                    total_pages,
                )

        except Exception as error:
            logger.error("Failed to read DOCX rendered pages {}: {}", filename, error)

        return page_documents

    async def extract_to_jsonl(
        self,
        source: str,
        filename: str,
        source_type: str = "docx",
        output_path: str = "./output.jsonl",
        document_id: str | None = None,
    ) -> str:
        """
        Extract DOCX to JSONL.

        Each JSONL row represents one rendered page.
        """
        page_documents = await self.read_pages(
            source=source,
            filename=filename,
            document_id=document_id,
            source_type=source_type,
        )

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        with output_file.open("w", encoding="utf-8") as file:
            for doc in page_documents:
                row = self._document_to_jsonl_row(doc)
                file.write(json.dumps(row, ensure_ascii=False) + "\n")

        logger.info(
            "Wrote {} extracted DOCX page records to {}",
            len(page_documents),
            output_file,
        )

        return str(output_file)

    def _convert_docx_to_pdf(
        self,
        source: str,
        output_dir: str,
    ) -> Path:
        """
        Convert DOCX to PDF using LibreOffice.

        Requires LibreOffice or soffice to be installed in the environment.
        """
        converter = shutil.which("libreoffice") or shutil.which("soffice")

        if not converter:
            raise RuntimeError(
                "LibreOffice/soffice is not installed. "
                "Install LibreOffice inside the server/container to extract DOCX by rendered pages."
            )

        input_path = Path(source).resolve()
        output_path = Path(output_dir).resolve()

        if not input_path.exists():
            raise FileNotFoundError(f"DOCX source file does not exist: {input_path}")

        output_path.mkdir(parents=True, exist_ok=True)

        profile_dir = output_path / f"lo_profile_{uuid4().hex}"
        profile_dir.mkdir(parents=True, exist_ok=True)

        env = os.environ.copy()
        env["HOME"] = str(output_path)

        command = [
            converter,
            f"-env:UserInstallation={profile_dir.as_uri()}",
            "--headless",
            "--nologo",
            "--nofirststartwizard",
            "--norestore",
            "--nolockcheck",
            "--nodefault",
            "--convert-to",
            "pdf:writer_pdf_Export",
            "--outdir",
            str(output_path),
            str(input_path),
        ]

        logger.info("Converting DOCX to PDF using LibreOffice: {}", input_path)

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            env=env,
        )

        if result.returncode != 0:
            raise RuntimeError(
                "LibreOffice failed to convert DOCX to PDF. "
                f"stdout={result.stdout} stderr={result.stderr}"
            )

        expected_pdf = output_path / f"{input_path.stem}.pdf"

        if expected_pdf.exists():
            return expected_pdf

        pdf_files = list(output_path.glob("*.pdf"))

        if not pdf_files:
            raise RuntimeError(
                f"LibreOffice conversion finished but no PDF was found in {output_path}. "
                f"stdout={result.stdout} stderr={result.stderr}"
            )

        return pdf_files[0]

    def _document_to_jsonl_row(self, document: Document) -> dict:
        return {
            "id": document.id,
            "project_id": document.project_id,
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