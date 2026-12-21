import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.main import app
from tests.db_utils import create_temp_db, drop_temp_db, run_alembic


@pytest.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c


@pytest.fixture(scope="session")
async def migrated_db_url():
    url = await create_temp_db()
    await run_alembic(url, "upgrade", "head")
    yield url
    await drop_temp_db(url)


@pytest.fixture(scope="session")
async def db_engine(migrated_db_url):
    engine = create_async_engine(migrated_db_url)
    yield engine
    await engine.dispose()


@pytest.fixture
async def session(db_engine):
    """Per-test session inside an outer transaction that is always rolled back."""
    async with db_engine.connect() as conn:
        trans = await conn.begin()
        s = AsyncSession(
            bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        yield s
        await s.close()
        await trans.rollback()


import redis.asyncio as aioredis

from app.cache.hold_store import HoldStore
from app.core.config import get_settings


@pytest.fixture
async def redis_test():
    """Redis DB 15, flushed before and after, so tests never touch app data."""
    base = get_settings().redis_url.rsplit("/", 1)[0]
    client = aioredis.from_url(f"{base}/15", decode_responses=True)
    await client.flushdb()
    yield client
    await client.flushdb()
    await client.aclose()


@pytest.fixture
def hold_store(redis_test):
    return HoldStore(redis_test)


from app.api.deps import get_redis
from app.db.session import get_session


@pytest.fixture
async def api(db_engine, redis_test):
    """HTTP client wired to the temporary Postgres DB and Redis DB 15."""

    async def _session():
        async with AsyncSession(db_engine, expire_on_commit=False) as s:
            yield s

    async def _redis():
        return redis_test

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_redis] = _redis
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


from app.api.deps import get_gateway
from tests.fakes import FakeGateway


@pytest.fixture
def gateway(api):
    gw = FakeGateway()
    app.dependency_overrides[get_gateway] = lambda: gw
    return gw


from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker


@pytest.fixture
def session_factory(db_engine):
    return async_sessionmaker(db_engine, expire_on_commit=False)


@pytest.fixture
async def clean_outbox(db_engine):
    """Isolate dispatcher tests from events/endpoints left behind by other tests."""
    async with db_engine.begin() as conn:
        await conn.execute(text("UPDATE outbox_events SET processed_at = now() WHERE processed_at IS NULL"))
        await conn.execute(text("UPDATE webhook_endpoints SET is_active = false"))


@pytest.fixture(autouse=True)
def _rate_limiting_off_by_default(monkeypatch):
    """Existing concurrency tests fire many requests per user; rate-limit tests re-enable it."""
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", False)
