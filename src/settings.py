from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_HOST: str = "mongodb://localhost:27017"
    DATABASE_NAME: str = "pdf_curation"

    USE_QDRANT_CLOUD: bool = False
    QDRANT_DATABASE_HOST: str = "localhost"
    QDRANT_DATABASE_PORT: int = 6333
    QDRANT_CLOUD_URL: str = ""
    QDRANT_API_KEY: str = ""

    EMBEDDING_SIZE: int = 384

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()