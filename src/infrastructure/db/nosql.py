import uuid
from abc import ABC
from typing import Generic, Type, TypeVar

from loguru import logger
from pydantic import UUID4, BaseModel, Field
from pymongo import errors

from infrastructure.db.mongo.mongo import mongo


T = TypeVar("T", bound="NoSQLBaseDocument")


class NoSQLBaseDocument(BaseModel, Generic[T], ABC):
    id: UUID4 = Field(default_factory=uuid.uuid4)

    def __eq__(self, value: object) -> bool:
        if not isinstance(value, self.__class__):
            return False

        return self.id == value.id

    def __hash__(self) -> int:
        return hash(self.id)

    @classmethod
    def get_collection_name(cls: Type[T]) -> str:
        if not hasattr(cls, "Settings") or not hasattr(cls.Settings, "name"):
            raise RuntimeError(
                "Document must define Settings.name as collection name"
            )

        return cls.Settings.name

    @classmethod
    def get_collection(cls: Type[T]):
        database = mongo.get_database()
        return database[cls.get_collection_name()]

    @classmethod
    def from_mongo(cls: Type[T], data: dict) -> T:
        if not data:
            raise ValueError("Data is empty")

        data = data.copy()
        mongo_id = data.pop("_id")

        return cls(**dict(data, id=mongo_id))

    def to_mongo(self: T, **kwargs) -> dict:
        exclude_unset = kwargs.pop("exclude_unset", False)
        by_alias = kwargs.pop("by_alias", True)

        parsed = self.model_dump(
            exclude_unset=exclude_unset,
            by_alias=by_alias,
            **kwargs,
        )

        if "_id" not in parsed and "id" in parsed:
            parsed["_id"] = str(parsed.pop("id"))

        for key, value in parsed.items():
            if isinstance(value, uuid.UUID):
                parsed[key] = str(value)

        return parsed

    def model_dump(self: T, **kwargs) -> dict:
        data = super().model_dump(**kwargs)

        for key, value in data.items():
            if isinstance(value, uuid.UUID):
                data[key] = str(value)

        return data

    async def save(self: T, **kwargs) -> T | None:
        collection = self.get_collection()

        try:
            await collection.insert_one(self.to_mongo(**kwargs))
            return self

        except errors.WriteError:
            logger.exception("Failed to insert document")
            return None

    @classmethod
    async def bulk_insert(cls: Type[T], documents: list[T], **kwargs) -> bool:
        if not documents:
            logger.warning("No documents to insert for {}", cls.__name__)
            return False

        collection = cls.get_collection()

        try:
            await collection.insert_many(
                [doc.to_mongo(**kwargs) for doc in documents]
            )
            return True

        except (errors.WriteError, errors.BulkWriteError):
            logger.exception("Failed to bulk insert documents: {}", cls.__name__)
            return False

    @classmethod
    async def find(cls: Type[T], **filter_options) -> T | None:
        collection = cls.get_collection()

        try:
            instance = await collection.find_one(filter_options)

            if instance:
                return cls.from_mongo(instance)

            return None

        except errors.OperationFailure:
            logger.exception("Failed to retrieve document")
            return None

    @classmethod
    async def bulk_find(cls: Type[T], **filter_options) -> list[T]:
        collection = cls.get_collection()

        try:
            cursor = collection.find(filter_options)
            instances = await cursor.to_list(length=None)

            return [cls.from_mongo(instance) for instance in instances]

        except errors.OperationFailure:
            logger.exception("Failed to retrieve documents")
            return []


    @classmethod
    async def find_all(cls: Type[T], limit: int | None = None) -> list[T]:
        collection = cls.get_collection()

        try:
            cursor = collection.find({})

            if limit is not None:
                cursor = cursor.limit(limit)

            instances = await cursor.to_list(length=limit)

            return [cls.from_mongo(instance) for instance in instances]

        except errors.OperationFailure:
            logger.exception("Failed to retrieve all documents: {}", cls.__name__)
            return []