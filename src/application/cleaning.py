import re
from abc import ABC, abstractmethod
from domain.document import Document
from application.utils import normalize_whitespace
from loguru import logger


class Cleaner(ABC):
    @abstractmethod
    def clean(self, document: Document) -> Document:
        pass

class TextCleaner(Cleaner):
    def clean(self, document: Document) -> Document:
        cleaned_text = document.text

        logger.info(f"Cleaning document: {document.filename}")

        # clean the text by removing null characters and extra whitespace
        cleaned_text = normalize_whitespace(document.text)

        logger.debug(f"Original length: {len(document.text)}")
        logger.debug(f"Cleaned length: {len(cleaned_text)}")

        return Document(
            id=document.id,
            filename=document.filename,
            text=cleaned_text,
            source_type=document.source_type,
            metadata=document.metadata,
            created_at=document.created_at,
        )


class HTMLCleaner(Cleaner):
    def clean(self, document: Document) -> Document:
        cleaned_text = document.text

        logger.info(f"Cleaning document: {document.filename}")

        # Remove HTML tags
        cleaned_text = re.sub(r"<[^>]+>", "", cleaned_text)

        # clean the text by removing null characters and extra whitespace
        cleaned_text = normalize_whitespace(cleaned_text)

        logger.debug(f"Original length: {len(document.text)}")
        logger.debug(f"Cleaned length: {len(cleaned_text)}")


        return Document(
            id=document.id,
            filename=document.filename,
            text=cleaned_text,
            source_type=document.source_type,
            metadata=document.metadata,
            created_at=document.created_at,
        )