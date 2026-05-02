from infrastructure.db.nosql import NoSQLBaseDocument



class MongoDocument(NoSQLBaseDocument):
    filename: str
    text: str
    metadata: dict = {}

    class Settings:
        name = "documents"


class MongoChunk(NoSQLBaseDocument):
    document_id: str
    filename: str
    text: str
    chunk_index: int
    metadata: dict = {}

    class Settings:
        name = "chunks"