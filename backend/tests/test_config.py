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
