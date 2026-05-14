# interface_adapters/api/routes/upload.py

from typing import Any

from fastapi import APIRouter, Depends, File, UploadFile

from application.dto.upload_documents import UploadedFileInput
from application.pipelines.run_upload_documents_pipeline import UploadDocuments
from infrastructure.db.mongo.repositories.mongo_document_repository import MongoDocumentRepository

from infrastructure.readers.reader_factory import DocumentReaderFactory

router = APIRouter(
    prefix="/api/v1",
    tags=["upload"],
    responses={404: {"description": "Not found"}},
)


@router.post("/upload")
async def upload_file(files: list[UploadFile] = File(...)) -> dict[str, Any]:

    uploaded_files = [
        UploadedFileInput(
            filename=file.filename or "unknown",
            content=await file.read(),
        )
        for file in files
    ]

    upload_documents = UploadDocuments(
        reader_factory=DocumentReaderFactory(),
        document_repository=MongoDocumentRepository(),
    )

    response = await upload_documents.execute(uploaded_files)

    return {
        "total_files": response.total_files,
        "results": [
            {
                "filename": result.filename,
                "status": result.status,
                "message": result.message,
                "data": result.data,
            }
            for result in response.results
        ],
    }