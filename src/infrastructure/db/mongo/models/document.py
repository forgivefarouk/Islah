from infrastructure.db.nosql import NoSQLBaseDocument
from pymongo import IndexModel, ASCENDING



class MongoDocument(NoSQLBaseDocument):
    filename: str
    text: str
    metadata: dict = {}
    document_key: str  # Unique key to identify document (e.g., filename + source_type)
    content_hash: str  # Hash of the document text for change detection


    class Settings:
        name = "documents"
        indexes = [
            IndexModel(
                [("document_key", ASCENDING)],
                unique=True,
            )
        ]


