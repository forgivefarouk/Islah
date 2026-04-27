from loguru import logger
from pypdf import PdfReader

from domain.document import Document


class PDFReader:
    def read(self, source: str, filename: str, source_type: str = "pdf") -> Document:
        logger.info("Reading PDF document: {}", filename)

        try:
            reader = PdfReader(source)
            pages_text: list[str] = []

            for page_number, page in enumerate(reader.pages, start=1):
                try:
                    page_text = page.extract_text() or ""
                    if page_text.strip():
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

            text = "\n".join(pages_text).strip()

            if not text:
                logger.warning("PDF has no extractable text: {}", filename)

            logger.info("Finished reading PDF document: {}", filename)

        except Exception as error:
            logger.error("Failed to read PDF document {}: {}", filename, error)
            text = ""

        return Document(
            filename=filename,
            text=text,
            source_type=source_type,
            metadata={
                "source": source,
                "reader": "pypdf",
            },
        )