from fastapi import APIRouter, Depends

from app.api.deps import require_role
from app.main import app
from app.models import User
from tests.api_helpers import login, new_user, sql

_router = APIRouter()


@_router.get("/_test/admin-only")
async def admin_only(user: User = Depends(require_role("admin"))):
    return {"id": str(user.id), "role": user.role}


app.include_router(_router)


async def test_admin_route_requires_authentication(api):
    r = await api.get("/_test/admin-only")
    assert r.status_code == 401


async def test_normal_user_gets_403_on_admin_route(api):
    _, _, headers = await new_user(api)
    r = await api.get("/_test/admin-only", headers=headers)
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"


async def test_admin_gets_200(api, db_engine):
    user, _, _ = await new_user(api)
    await sql(db_engine, "UPDATE users SET role = 'admin' WHERE id = :id", id=user["id"])
    tokens = await login(api, user["email"])
    r = await api.get("/_test/admin-only",
                      headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert r.status_code == 200 and r.json()["role"] == "admin"


async def test_role_is_read_from_db_not_from_stale_token(api, db_engine):
    user, _, headers = await new_user(api)  # token issued while still a normal user
    await sql(db_engine, "UPDATE users SET role = 'admin' WHERE id = :id", id=user["id"])
    assert (await api.get("/_test/admin-only", headers=headers)).status_code == 200
    await sql(db_engine, "UPDATE users SET role = 'user' WHERE id = :id", id=user["id"])
    assert (await api.get("/_test/admin-only", headers=headers)).status_code == 403
