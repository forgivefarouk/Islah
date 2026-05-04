from fastapi import APIRouter, File, UploadFile
from typing import List
from settings import settings
import os, shutil, tempfile

from application.chunking import RecursiveTextChunker
from application.ingest import DocumentIngestor
from infrastructure.repositories.mongo_chunk_repository import MongoChunkRepository
from infrastructure.repositories.mongo_document_repository import MongoDocumentRepository
from infrastructure.readers.pdf_reader import PDFReader
from infrastructure.readers.txt_reader import TXTReader


router = APIRouter(
    prefix="/api/v1",
    tags=["upload"],
    responses={404: {"description": "Not found"}},
)


@router.post("/upload")
async def upload_file(files: List[UploadFile]):
    results = []

    for file in files:
        suffix = os.path.splitext(file.filename)[1].lower()

        if suffix not in [".pdf", ".txt"]:
            results.append({
                "filename": file.filename,
                "status": "error",
                "message": "Only PDF and TXT files are supported"
            })
            continue

        file_path = None

        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                shutil.copyfileobj(file.file, tmp)
                file_path = tmp.name

            if suffix == ".pdf":
                reader = PDFReader()
                source_type = "pdf"
            else:
                reader = TXTReader()
                source_type = "txt"

            ingestor = DocumentIngestor(
                reader=reader,
                repository=MongoDocumentRepository(),
            )

            result = await ingestor.ingest_to_jsonl(
                source=file_path,
                filename=file.filename,
                source_type=source_type,
                output_path=f"./data/inputs/{file.filename}.jsonl"
            )

            results.append(result)

        except Exception as e:
            results.append(result)

        finally:
            if file_path and os.path.exists(file_path):
                os.remove(file_path)

    return {
        "total_files": len(files),
        "results": results
    }
