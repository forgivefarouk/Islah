from application.ports.reader import DocumentReader
from infrastructure.readers.pdf_reader import PDFReader
from infrastructure.readers.txt_reader import TXTReader
from infrastructure.readers.jsonl_reader import JSONLReader


class DocumentReaderFactory:
    def is_supported(self, suffix: str) -> bool:
        return suffix in {".pdf", ".txt", ".jsonl"}

    def get_reader(self, suffix: str) -> tuple[DocumentReader, str]:
        if suffix == ".pdf":
            return PDFReader(), "pdf"

        if suffix == ".txt":
            return TXTReader(), "txt"

        if suffix == ".jsonl":
            return JSONLReader(), "jsonl"

        raise ValueError(f"Unsupported file type: {suffix}")