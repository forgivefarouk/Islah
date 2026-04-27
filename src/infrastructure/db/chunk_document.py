from infrastructure.db.nosql import NoSQLBaseDocument


class ChunkDocument(NoSQLBaseDocument):
    document_id: str
    filename: str
    text: str
    chunk_index: int
    metadata: dict = {}

    class Settings:
        name = "chunks"