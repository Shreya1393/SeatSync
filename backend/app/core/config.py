from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str
    redis_url: str

    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 7

    hold_ttl_seconds: int = 600
    max_hold_quantity: int = 4

    payment_failure_rate: float = 0.0
    payment_latency_ms: int = 0
    payment_max_attempts: int = 3
    payment_retry_base_delay_s: float = 0.1

    search_cache_enabled: bool = True
    search_cache_ttl_seconds: int = 45  # keep within 30-60

    @model_validator(mode="after")
    def _check_secret(self):
        if self.app_env == "production" and (
            self.jwt_secret == "change-me" or len(self.jwt_secret) < 32
        ):
            raise ValueError("JWT_SECRET must be a strong value (>=32 chars) in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
