from pymongo import ASCENDING, IndexModel

from infrastructure.db.nosql import NoSQLBaseDocument


class MongoChunk(NoSQLBaseDocument):
    project_id: str
    document_id: str
    filename: str
    text: str
    chunk_index: int
    metadata: dict = {}
    chunk_key: str
    content_hash: str

    class Settings:
        name = "chunks"
        indexes = [
            IndexModel(
                [("project_id", ASCENDING), ("chunk_key", ASCENDING)],
                unique=True,
            ),
            IndexModel([("project_id", ASCENDING), ("document_id", ASCENDING)]),
        ]
