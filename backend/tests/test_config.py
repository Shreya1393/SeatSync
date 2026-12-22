from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings

BASE = {"database_url": "postgresql+asyncpg://u:p@h/db", "redis_url": "redis://h:6379/0"}


def make(**overrides) -> Settings:
    return Settings(_env_file=None, **{**BASE, **overrides})


def test_production_rejects_the_default_secret():
    with pytest.raises(ValidationError):
        make(app_env="production", jwt_secret="change-me")


def test_production_rejects_a_short_secret():
    with pytest.raises(ValidationError):
        make(app_env="production", jwt_secret="a" * 31)


def test_production_accepts_a_strong_secret():
    assert make(app_env="production", jwt_secret="a" * 32).app_env == "production"


def test_development_allows_the_default_secret():
    assert make(app_env="development", jwt_secret="change-me").jwt_secret == "change-me"


def test_prod_env_example_cannot_be_deployed_unedited():
    example = Path(__file__).resolve().parents[2] / ".env.prod.example"
    if not example.exists():  # running inside the backend-only dev container
        pytest.skip(".env.prod.example not visible from here")
    lines = dict(
        line.split("=", 1) for line in example.read_text().splitlines()
        if "=" in line and not line.lstrip().startswith("#")
    )
    assert lines["APP_ENV"] == "production"
    with pytest.raises(ValidationError):
        make(app_env="production", jwt_secret=lines["JWT_SECRET"])


def test_plain_postgres_urls_get_the_async_driver():
    assert make(database_url="postgresql://u:p@h:5432/db").database_url == "postgresql+asyncpg://u:p@h:5432/db"
    assert make(database_url="postgres://u:p@h/db").database_url == "postgresql+asyncpg://u:p@h/db"


def test_async_postgres_urls_are_left_alone():
    url = "postgresql+asyncpg://u:p@h:5432/db"
    assert make(database_url=url).database_url == url


def test_libpq_sslmode_is_translated_for_asyncpg():
    url = make(database_url="postgresql://u:p@h/db?sslmode=require").database_url
    assert url.endswith("?ssl=require")


def test_redis_urls_without_a_database_number_default_to_db_0():
    assert make(redis_url="redis://red-abc:6379").redis_url == "redis://red-abc:6379/0"
    assert make(redis_url="rediss://:pw@red-abc:6379").redis_url == "rediss://:pw@red-abc:6379/0"


def test_redis_urls_with_a_database_number_are_kept():
    assert make(redis_url="redis://red-abc:6379/3").redis_url == "redis://red-abc:6379/3"


def test_other_databases_can_still_be_derived_from_the_redis_url():
    base = make(redis_url="redis://red-abc:6379").redis_url.rsplit("/", 1)[0]
    assert f"{base}/1" == "redis://red-abc:6379/1"
