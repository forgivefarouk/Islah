from application.ports.reader import DocumentReader
from infrastructure.readers.pdf_reader import PDFReader
from infrastructure.readers.txt_reader import TXTReader
from infrastructure.readers.jsonl_reader import JSONLReader
from infrastructure.readers.docx_reader import DOCXReader

class DocumentReaderFactory:
    def is_supported(self, suffix: str) -> bool:
        return suffix in {".pdf", ".txt", ".jsonl", ".docx"}

    def get_reader(self, suffix: str) -> tuple[DocumentReader, str]:
        if suffix == ".pdf":
            return PDFReader(), "pdf"

        if suffix == ".txt":
            return TXTReader(), "txt"

        if suffix == ".jsonl":
            return JSONLReader(), "jsonl"

        if suffix == ".docx":
            return DOCXReader(), "docx"


        raise ValueError(f"Unsupported file type: {suffix}")