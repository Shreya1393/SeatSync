from tests.db_utils import create_temp_db, drop_temp_db, run_alembic


async def test_upgrade_downgrade_upgrade_roundtrip():
    url = await create_temp_db()
    try:
        await run_alembic(url, "upgrade", "head")
        await run_alembic(url, "downgrade", "base")
        await run_alembic(url, "upgrade", "head")
    finally:
        await drop_temp_db(url)
