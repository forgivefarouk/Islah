import os
import shutil
import tempfile

from fastapi import FastAPI, UploadFile, File

from application.chunking import RecursiveTextChunker
from application.ingest import DocumentIngestor
from infrastructure.repositories.mongo_chunk_repository import MongoChunkRepository
from infrastructure.repositories.mongo_document_repository import MongoDocumentRepository
from infrastructure.readers.pdf_reader import PDFReader
from infrastructure.readers.txt_reader import TXTReader
from src.infrastructure.logging import setup_logger

import cProfile
import pstats
import io
from fastapi import FastAPI, Request
from starlette.middleware.base import BaseHTTPMiddleware

logger = setup_logger()


app = FastAPI(title="PDF Curation App")


class ProfilingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        profiler = cProfile.Profile()
        profiler.enable()

        response = await call_next(request)

        profiler.disable()

        path = request.url.path.replace("/", "_") or "root"
        profile_file = f"profile{path}.prof"

        profiler.dump_stats(profile_file)

        s = io.StringIO()
        stats = pstats.Stats(profiler, stream=s)
        stats.sort_stats("cumulative")
        stats.print_stats(20)

        print(s.getvalue())

        return response


app.add_middleware(ProfilingMiddleware)



from fastapi import UploadFile, File
from typing import List
import os, shutil, tempfile

@app.post("/upload")
def upload_file(files: List[UploadFile]):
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

            result = ingestor.ingest_to_jsonl(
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
