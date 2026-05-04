from loguru import logger

from domain.entities.document import Document
from domain.repositories.ports import DocumentReader

class TXTReader(DocumentReader):
    async def read(self, source: str, filename: str, source_type: str = "txt") -> Document:
        logger.info("Reading TXT document: {}", filename)

        try:
            with open(source, "r", encoding="utf-8") as f:
                text = f.read()

            if not text.strip():
                logger.warning("TXT file is empty: {}", filename)

            logger.info("Finished reading TXT document: {}", filename)

        except UnicodeDecodeError:
            logger.warning(
                "UTF-8 decoding failed for {}. Trying fallback encoding...",
                filename,
            )
            try:
                with open(source, "r", encoding="latin-1") as f:
                    text = f.read()
            except Exception as e:
                logger.error("Failed to read TXT document {}: {}", filename, e)
                text = ""

        except Exception as e:
            logger.error("Failed to read TXT document {}: {}", filename, e)
            text = ""

        return Document(
            filename=filename,
            text=text,
            source_type=source_type,
            metadata={
                "source": source,
                "reader": "txt",
            },
        )