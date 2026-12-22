from functools import lru_cache
from urllib.parse import urlsplit, urlunsplit

from pydantic import field_validator, model_validator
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

    celery_broker_url: str | None = None  # defaults to redis_url with database /1

    email_backend: str = "console"  # console | smtp
    email_from: str = "SeatSync <no-reply@seatsync.local>"
    smtp_host: str = "sandbox.smtp.mailtrap.io"
    smtp_port: int = 2525
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_starttls: bool = True

    webhook_timeout_seconds: float = 5.0
    webhook_max_attempts: int = 8
    webhook_allow_private_targets: bool = False
    outbox_batch_size: int = 100

    cors_origins: str = "http://localhost:5173"  # comma-separated list

    db_pool_size: int = 10
    db_max_overflow: int = 20

    rate_limit_enabled: bool = True
    rate_limit_hold_capacity: int = 10
    rate_limit_hold_per_minute: int = 30
    rate_limit_booking_capacity: int = 5
    rate_limit_booking_per_minute: int = 20

    @field_validator("database_url")
    @classmethod
    def _use_asyncpg_driver(cls, v: str) -> str:
        """Hosts such as Render hand out plain postgresql:// URLs; SQLAlchemy needs the async driver."""
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                v = "postgresql+asyncpg://" + v[len(prefix):]
                break
        return v.replace("sslmode=", "ssl=")  # asyncpg spells libpq's sslmode as ssl

    @field_validator("redis_url")
    @classmethod
    def _default_redis_db(cls, v: str) -> str:
        """Render's Key Value URL has no /<db> suffix, but the code derives other databases from it."""
        parts = urlsplit(v)
        if parts.path in ("", "/"):
            return urlunsplit(parts._replace(path="/0"))
        return v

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
