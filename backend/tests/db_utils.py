import asyncio
import os
import sys
import uuid
from pathlib import Path

import asyncpg
from sqlalchemy.engine import make_url

from app.core.config import get_settings

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _dsn(database: str) -> str:
    url = make_url(get_settings().database_url).set(database=database)
    return url.render_as_string(hide_password=False)


async def create_temp_db() -> str:
    """Create a throwaway database; return its SQLAlchemy (asyncpg) URL."""
    name = f"seatsync_test_{uuid.uuid4().hex[:8]}"
    conn = await asyncpg.connect(_dsn("postgres").replace("+asyncpg", ""))
    try:
        await conn.execute(f'CREATE DATABASE "{name}"')
    finally:
        await conn.close()
    return _dsn(name)


async def drop_temp_db(url: str) -> None:
    name = make_url(url).database
    conn = await asyncpg.connect(_dsn("postgres").replace("+asyncpg", ""))
    try:
        await conn.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    finally:
        await conn.close()


async def run_alembic(url: str, *args: str) -> None:
    env = {**os.environ, "DATABASE_URL": url}
    proc = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "alembic", *args,
        cwd=BACKEND_DIR, env=env,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
    )
    out, _ = await proc.communicate()
    assert proc.returncode == 0, out.decode()
