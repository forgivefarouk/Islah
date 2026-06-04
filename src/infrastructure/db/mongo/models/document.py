from pymongo import ASCENDING, IndexModel

from infrastructure.db.nosql import NoSQLBaseDocument


class MongoDocument(NoSQLBaseDocument):
    project_id: str
    filename: str
    text: str
    source_type: str
    metadata: dict = {}
    document_key: str
    content_hash: str

    class Settings:
        name = "documents"
        indexes = [
            IndexModel(
                [("project_id", ASCENDING), ("document_key", ASCENDING)],
                unique=True,
            ),
            IndexModel([("project_id", ASCENDING)]),
        ]
