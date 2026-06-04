from typing import Any

from fastapi import APIRouter, File, UploadFile

from application.dto.upload_documents import UploadedFileInput
from application.pipelines.run_upload_documents_pipeline import UploadDocuments
from infrastructure.db.mongo.repositories.mongo_document_repository import MongoDocumentRepository
from infrastructure.readers.reader_factory import DocumentReaderFactory

router = APIRouter(
    prefix="/api/v1",
    tags=["upload"],
    responses={404: {"description": "Not found"}},
)


@router.post("/projects/{project_id}/upload")
async def upload_file(
    project_id: str,
    files: list[UploadFile] = File(...),
) -> dict[str, Any]:
    uploaded_files = [
        UploadedFileInput(
            project_id=project_id,
            filename=file.filename or "unknown",
            content=await file.read(),
        )
        for file in files
    ]

    upload_documents = UploadDocuments(
        reader_factory=DocumentReaderFactory(),
        document_repository=MongoDocumentRepository(),
    )

    response = await upload_documents.execute(
        project_id=project_id,
        files=uploaded_files,
    )

    return {
        "project_id": response.project_id,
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
