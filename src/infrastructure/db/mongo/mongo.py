from loguru import logger
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo.errors import ConnectionFailure

from settings import settings


class MongoDatabaseConnector:
    _instance: "MongoDatabaseConnector | None" = None

    def __new__(cls) -> "MongoDatabaseConnector":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.client = None
            cls._instance.database = None

        return cls._instance

    async def connect(self) -> None:
        if self.client is not None:
            return

        try:
            self.client = AsyncIOMotorClient(settings.DATABASE_HOST)

            await self.client.admin.command("ping")

            self.database = self.client[settings.DATABASE_NAME]

            logger.info("Connected to MongoDB: {}", settings.DATABASE_HOST)

        except ConnectionFailure as error:
            logger.error("Could not connect to MongoDB: {}", error)
            raise

    def get_database(self) -> AsyncIOMotorDatabase:
        if self.database is None:
            raise RuntimeError("MongoDB database is not initialized")

        return self.database

    def get_client(self) -> AsyncIOMotorClient:
        if self.client is None:
            raise RuntimeError("MongoDB client is not initialized")

        return self.client

    async def close(self) -> None:
        if self.client is not None:
            self.client.close()
            self.client = None
            self.database = None
            logger.info("MongoDB connection closed")


mongo = MongoDatabaseConnector()