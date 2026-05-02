from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_HOST: str = "mongodb://localhost:27017"
    DATABASE_NAME: str = "pdf_curation"

    RAY_ADDRESS: str = "127.0.0.1:6379"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()