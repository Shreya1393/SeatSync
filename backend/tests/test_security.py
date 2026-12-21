import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest

from app.core.config import get_settings
from app.core.errors import InvalidToken
from app.services.auth import (
    create_access_token, decode_access_token, hash_password, verify_password,
)


async def test_password_hash_roundtrip():
    h = await hash_password("s3cret-pass")
    assert h != "s3cret-pass" and h.startswith("$argon2id$")
    assert await verify_password(h, "s3cret-pass") is True
    assert await verify_password(h, "wrong") is False
    assert await verify_password("not-a-hash", "x") is False


def test_access_token_roundtrip_and_claims():
    user = SimpleNamespace(id=uuid.uuid4(), role="admin")
    token, ttl = create_access_token(user)
    claims = decode_access_token(token)
    assert claims["sub"] == str(user.id) and claims["role"] == "admin"
    assert claims["type"] == "access" and ttl == get_settings().access_token_ttl_minutes * 60


def test_expired_tampered_and_wrong_type_tokens_rejected():
    s = get_settings()
    now = datetime.now(timezone.utc)
    base = {"sub": str(uuid.uuid4()), "jti": "j", "iat": now - timedelta(hours=1)}
    expired = jwt.encode({**base, "type": "access", "exp": now - timedelta(minutes=30)},
                         s.jwt_secret, algorithm=s.jwt_algorithm)
    wrong_type = jwt.encode({**base, "type": "refresh", "exp": now + timedelta(minutes=5)},
                            s.jwt_secret, algorithm=s.jwt_algorithm)
    forged = jwt.encode({**base, "type": "access", "exp": now + timedelta(minutes=5)},
                        "another-secret-another-secret-123456", algorithm=s.jwt_algorithm)
    for bad in (expired, wrong_type, forged, "garbage"):
        with pytest.raises(InvalidToken):
            decode_access_token(bad)
