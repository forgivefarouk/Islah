from fastapi import APIRouter
from typing import List
from settings import settings

router = APIRouter(
    prefix="/api/v1",
    tags=["base"],
    responses={404: {"description": "Not found"}},
)


@router.get("/health")
async def health_check():
    return {"status": "ok"}