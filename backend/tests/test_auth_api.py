import asyncio
import uuid
from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import get_settings
from tests.api_helpers import PASSWORD, login, new_user, signup, sql, unique_email


async def test_signup_creates_normal_user_without_leaking_secrets(api):
    r = await api.post("/auth/signup", json={
        "email": "Ann.Lee@Example.com", "password": PASSWORD, "full_name": "Ann"})
    assert r.status_code == 201
    body = r.json()
    assert body["role"] == "user" and body["email"] == "ann.lee@example.com"
    assert "password" not in body and "password_hash" not in body


async def test_signup_cannot_self_assign_admin(api):
    r = await api.post("/auth/signup", json={
        "email": unique_email(), "password": PASSWORD, "full_name": "X", "role": "admin"})
    assert r.status_code == 201 and r.json()["role"] == "user"


async def test_duplicate_email_is_409_case_insensitive(api):
    email = unique_email()
    await signup(api, email)
    r = await api.post("/auth/signup", json={
        "email": email.upper(), "password": PASSWORD, "full_name": "Dup"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "email_taken"


async def test_signup_validation_errors_use_envelope(api):
    r = await api.post("/auth/signup", json={"email": "nope", "password": "short", "full_name": ""})
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "validation_error"
    fields = {d["field"] for d in err["details"]}
    assert {"body.email", "body.password", "body.full_name"} <= fields


async def test_login_and_me(api):
    user, tokens, headers = await new_user(api)
    assert tokens["token_type"] == "bearer" and tokens["expires_in"] > 0
    r = await api.get("/auth/me", headers=headers)
    assert r.status_code == 200 and r.json()["id"] == user["id"]


async def test_wrong_password_and_unknown_email_look_identical(api):
    user = await signup(api)
    bad_pw = await api.post("/auth/login", json={"email": user["email"], "password": "wrong-password"})
    unknown = await api.post("/auth/login", json={"email": unique_email(), "password": PASSWORD})
    assert bad_pw.status_code == unknown.status_code == 401
    a, b = bad_pw.json()["error"], unknown.json()["error"]
    assert a["code"] == b["code"] == "invalid_credentials" and a["message"] == b["message"]


async def test_me_rejects_missing_garbage_and_expired_tokens(api):
    user, _, _ = await new_user(api)
    r = await api.get("/auth/me")
    assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"
    r = await api.get("/auth/me", headers={"Authorization": "Bearer garbage"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_token"

    s, now = get_settings(), datetime.now(timezone.utc)
    expired = jwt.encode(
        {"sub": user["id"], "role": "user", "type": "access", "jti": uuid.uuid4().hex,
         "iat": now - timedelta(hours=1), "exp": now - timedelta(minutes=30)},
        s.jwt_secret, algorithm=s.jwt_algorithm)
    r = await api.get("/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401


async def test_refresh_rotates_and_old_token_reuse_revokes_family(api):
    _, t1, _ = await new_user(api)
    r = await api.post("/auth/refresh", json={"refresh_token": t1["refresh_token"]})
    assert r.status_code == 200
    t2 = r.json()
    assert t2["refresh_token"] != t1["refresh_token"]

    reuse = await api.post("/auth/refresh", json={"refresh_token": t1["refresh_token"]})
    assert reuse.status_code == 401 and reuse.json()["error"]["code"] == "invalid_token"
    after = await api.post("/auth/refresh", json={"refresh_token": t2["refresh_token"]})
    assert after.status_code == 401  # whole family revoked


async def test_unknown_and_expired_refresh_tokens_rejected(api, db_engine):
    r = await api.post("/auth/refresh", json={"refresh_token": "x" * 40})
    assert r.status_code == 401
    user, tokens, _ = await new_user(api)
    await sql(db_engine,
              "UPDATE refresh_tokens SET expires_at = now() - interval '1 minute' "
              "WHERE user_id = :uid", uid=user["id"])
    r = await api.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 401


async def test_concurrent_refresh_with_same_token_only_one_wins(api):
    _, tokens, _ = await new_user(api)
    rs = await asyncio.gather(*[
        api.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
        for _ in range(10)])
    codes = [r.status_code for r in rs]
    assert codes.count(200) == 1 and codes.count(401) == 9


async def test_logout_revokes_refresh_and_denylists_access_token(api):
    _, tokens, headers = await new_user(api)
    r = await api.post("/auth/logout", headers=headers,
                       json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 204
    assert (await api.get("/auth/me", headers=headers)).status_code == 401
    r = await api.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 401


async def test_logout_is_idempotent_for_unknown_tokens(api):
    r = await api.post("/auth/logout", json={"refresh_token": "y" * 40})
    assert r.status_code == 204


async def test_deactivated_user_loses_access_immediately(api, db_engine):
    user, _, headers = await new_user(api)
    await sql(db_engine, "UPDATE users SET is_active = false WHERE id = :id", id=user["id"])
    assert (await api.get("/auth/me", headers=headers)).status_code == 401
    r = await api.post("/auth/login", json={"email": user["email"], "password": PASSWORD})
    assert r.status_code == 401
