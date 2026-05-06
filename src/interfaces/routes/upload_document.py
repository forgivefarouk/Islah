from fastapi import APIRouter, File, UploadFile
from typing import List
from pathlib import Path
import os
import tempfile

from infrastructure.repositories.mongo_document_repository import MongoDocumentRepository
from infrastructure.readers.pdf_reader import PDFReader
from infrastructure.readers.txt_reader import TXTReader
from infrastructure.readers.jsonl_reader import JSONLReader
from application.ingest_document_to_jsonl import DocumentIngestorToJSONL


router = APIRouter(
    prefix="/api/v1",
    tags=["upload"],
    responses={404: {"description": "Not found"}},
)


@router.post("/upload")
async def upload_file(files: List[UploadFile] = File(...)):
    results = []

    for file in files:
        original_filename = file.filename
        file_stem = Path(original_filename).stem
        suffix = Path(original_filename).suffix.lower()

        if suffix not in [".pdf", ".txt", ".jsonl"]:
            results.append({
                "filename": original_filename,
                "status": "error",
                "message": "Only PDF, TXT, and JSONL files are supported"
            })
            continue

        file_path = None

        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                content = await file.read()
                tmp.write(content)
                file_path = tmp.name

            if suffix == ".pdf":
                reader = PDFReader()
                source_type = "pdf"
                output_path = f"./data/inputs/{file_stem}.jsonl"

            elif suffix == ".txt":
                reader = TXTReader()
                source_type = "txt"
                output_path = f"./data/inputs/{file_stem}.jsonl"

            elif suffix == ".jsonl":
                reader = JSONLReader()
                source_type = "jsonl"

                # If your JSONLReader only copies JSONL files to a directory,
                # output_path should be a directory, not a file path.
                output_path = "./data/inputs"

            ingestor = DocumentIngestorToJSONL(
                reader=reader,
                repository=MongoDocumentRepository(),
            )

            result = await ingestor.ingest(
                source=file_path,
                filename=file_stem,
                source_type=source_type,
                output_path=output_path,
            )

            results.append(result)

        except Exception as e:
            results.append({
                "filename": original_filename,
                "status": "error",
                "message": str(e),
            })

        finally:
            if file_path and os.path.exists(file_path):
                os.remove(file_path)

    return {
        "total_files": len(files),
        "results": results,
    }