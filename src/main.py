import os
import shutil
import tempfile

from fastapi import FastAPI, UploadFile, File

from application.cleaning import TextCleaner
from application.chunking import RecursiveTextChunker
from application.ingest import DocumentIngestor
from infrastructure.mongo_repository import MongoChunkRepository
from infrastructure.readers.pdf_reader import PDFReader
from infrastructure.readers.txt_reader import TXTReader
from src.infrastructure.logging import setup_logger

logger = setup_logger()


app = FastAPI(title="PDF Curation App")


@app.post("/upload")
def upload_file(file: UploadFile = File(...)):
    suffix = os.path.splitext(file.filename)[1].lower()

    if suffix not in [".pdf", ".txt"]:
        return {"status": "error", "message": "Only PDF and TXT files are supported"}

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        shutil.copyfileobj(file.file, tmp)
        file_path = tmp.name

    try:
        if suffix == ".pdf":
            reader = PDFReader()
            source_type = "pdf"
        else:
            reader = TXTReader()
            source_type = "txt"

        ingestor = DocumentIngestor(
            reader=reader,
            cleaner=TextCleaner(),
            chunker=RecursiveTextChunker(chunk_size=500, chunk_overlap=50),
            repository=MongoChunkRepository(),
        )

        return ingestor.ingest(
            source=file_path,
            filename=file.filename,
            source_type=source_type,
        )

    finally:
        if os.path.exists(file_path):
            os.remove(file_path)