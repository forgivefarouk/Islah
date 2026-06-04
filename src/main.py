import os
import shutil
import tempfile

from fastapi import FastAPI, UploadFile, File, Request
from contextlib import asynccontextmanager
from infrastructure.logging import setup_logger
from infrastructure.db.mongo.mongo import mongo
from interfaces.routes.base import router as base_router
from interfaces.routes.upload_document import router as upload_router
from interfaces.routes.cleaning_pipeline import router as cleaning_pipeline
from interfaces.routes.synthetic_sft import router as synthetic_sft_router

logger = setup_logger()





@asynccontextmanager
async def lifespan(app: FastAPI):
    await mongo.connect()
    yield
    await mongo.close()


app = FastAPI(lifespan=lifespan)



app.include_router(base_router)
app.include_router(upload_router)
app.include_router(cleaning_pipeline)
app.include_router(synthetic_sft_router)


