from loguru import logger
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure

from settings import settings


class MongoDatabaseConnector:
    _instance: MongoClient | None = None

    def __new__(cls) -> MongoClient:
        if cls._instance is None:
            try:
                cls._instance = MongoClient(settings.DATABASE_HOST)
                logger.info("Connected to MongoDB: {}", settings.DATABASE_HOST)

            except ConnectionFailure as error:
                logger.error("Could not connect to MongoDB: {}", error)
                raise

        return cls._instance


connection = MongoDatabaseConnector()