import uuid

from sqlalchemy import text

PASSWORD = "correct-horse-1"


def unique_email() -> str:
    return f"user{uuid.uuid4().hex[:10]}@example.com"


async def signup(api, email=None, password=PASSWORD, full_name="Test User") -> dict:
    r = await api.post("/auth/signup", json={
        "email": email or unique_email(), "password": password, "full_name": full_name})
    assert r.status_code == 201, r.text
    return r.json()


async def login(api, email, password=PASSWORD) -> dict:
    r = await api.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


async def new_user(api):
    """Returns (user_json, tokens, auth_headers)."""
    user = await signup(api)
    tokens = await login(api, user["email"])
    return user, tokens, {"Authorization": f"Bearer {tokens['access_token']}"}


async def sql(engine, statement: str, **params) -> None:
    async with engine.begin() as conn:
        await conn.execute(text(statement), params)
