from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_HOST: str = "mongodb://localhost:27017"
    DATABASE_NAME: str = "pdf_curation"

    RAY_ADDRESS: str = "127.0.0.1:6379"
    CELERY_BROKER_URL: str = "amqp://islah_user:islah_rabbitmq_2222@localhost:5672/islah_vhost"
    CELERY_RESULT_BACKEND: str = "redis://:islah_redis_2222@localhost:6379/0"
    CELERY_TASK_SERIALIZER: str = "json"
    CELERY_TASK_TIME_LIMIT: int = 600
    CELERY_TASK_ACKS_LATE: bool = False
    CELERY_WORKER_CONCURRENCY: int = 2
    CELERY_FLOWER_PASSWORD: str = "islah_flower_2222"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()