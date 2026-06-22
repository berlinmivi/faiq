from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
import os


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=f".env.{os.getenv('APP_ENV', 'development')}",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    app_env: str
    app_host: str
    app_port: int

    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    db_pool_min: int
    db_pool_max: int

    log_db_host: str
    log_db_port: int
    log_db_name: str
    log_db_user: str
    log_db_password: str
    log_db_pool_min: int
    log_db_pool_max: int

    embedding_model: str
    loki_url: str


@lru_cache
def get_settings() -> Settings:
    return Settings()