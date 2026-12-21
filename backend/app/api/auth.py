from dataclasses import asdict

from fastapi import APIRouter, Depends, Response
from fastapi.security import HTTPAuthorizationCredentials
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import bearer_scheme, get_current_user, get_redis
from app.core.errors import InvalidToken
from app.db.session import get_session
from app.models import User
from app.schemas.auth import (
    LoginRequest, LogoutRequest, RefreshRequest, SignupRequest, TokenPairOut, UserOut,
)
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=UserOut, status_code=201)
async def signup(body: SignupRequest, session: AsyncSession = Depends(get_session)):
    return await auth_service.signup(
        session, email=body.email, password=body.password, full_name=body.full_name
    )


@router.post("/login", response_model=TokenPairOut)
async def login(body: LoginRequest, session: AsyncSession = Depends(get_session)):
    pair = await auth_service.login(session, body.email, body.password)
    return TokenPairOut(**asdict(pair))


@router.post("/refresh", response_model=TokenPairOut)
async def refresh(body: RefreshRequest, session: AsyncSession = Depends(get_session)):
    pair = await auth_service.refresh(session, body.refresh_token)
    return TokenPairOut(**asdict(pair))


@router.post("/logout", status_code=204, response_class=Response)
async def logout(
    body: LogoutRequest,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(get_redis),
):
    await auth_service.revoke_refresh_family(session, body.refresh_token)
    if creds is not None:  # best effort: also kill the current access token
        try:
            claims = auth_service.decode_access_token(creds.credentials)
            await auth_service.denylist_access_token(redis, claims)
        except InvalidToken:
            pass
    return Response(status_code=204)


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return user
