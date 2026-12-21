from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str
    redis_url: str
    jwt_secret: str = "change-me"

    hold_ttl_seconds: int = 600
    max_hold_quantity: int = 4


@lru_cache
def get_settings() -> Settings:
    return Settings()
