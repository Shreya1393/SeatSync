import asyncio
import hashlib
import hmac
import ipaddress
import json
import logging
import random
import secrets
import socket
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import httpx
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.errors import InvalidWebhookUrl, WebhookNotFound
from app.models import OutboxEvent, User, WebhookDelivery, WebhookEndpoint
from app.services.audit import record_audit

log = logging.getLogger(__name__)
SIGNATURE_HEADER = "X-SeatSync-Signature"


# ---------- signing ----------
def generate_secret() -> str:
    return "whsec_" + secrets.token_hex(24)


def sign(secret: str, body: bytes, timestamp: int) -> str:
    mac = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={mac}"


def verify_signature(secret: str, body: bytes, header: str, *, tolerance: int = 300, now: float | None = None) -> bool:
    """For webhook receivers: constant-time compare plus a replay window."""
    try:
        parts = dict(p.split("=", 1) for p in header.split(","))
        timestamp = int(parts["t"])
        provided = parts["v1"]
    except (KeyError, ValueError):
        return False
    if abs((now if now is not None else time.time()) - timestamp) > tolerance:
        return False
    expected = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, provided)


# ---------- SSRF protection ----------
class UnsafeWebhookURL(ValueError):
    pass


def _resolve(host: str, port: int):
    try:
        return [ipaddress.ip_address(host)]
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise UnsafeWebhookURL(f"could not resolve host {host!r}") from exc
    return [ipaddress.ip_address(i[4][0].split("%")[0]) for i in infos]


def validate_webhook_url(url: str, *, allow_private: bool | None = None, require_https: bool | None = None) -> None:
    s = get_settings()
    allow_private = s.webhook_allow_private_targets if allow_private is None else allow_private
    require_https = (s.app_env == "production") if require_https is None else require_https
    if len(url) > 2048:
        raise UnsafeWebhookURL("URL is too long")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise UnsafeWebhookURL("malformed URL")
    if parts.scheme not in ("http", "https"):
        raise UnsafeWebhookURL("URL scheme must be http or https")
    if require_https and parts.scheme != "https":
        raise UnsafeWebhookURL("https is required")
    if not parts.hostname:
        raise UnsafeWebhookURL("URL must include a host")
    if parts.username or parts.password:
        raise UnsafeWebhookURL("credentials in the URL are not allowed")
    ips = _resolve(parts.hostname, port or (443 if parts.scheme == "https" else 80))
    if not allow_private:
        for ip in ips:
            if getattr(ip, "ipv4_mapped", None):
                ip = ip.ipv4_mapped
            if not ip.is_global:
                raise UnsafeWebhookURL(f"target address {ip} is not allowed")


# ---------- delivery ----------
def backoff_seconds(attempt: int, rng: Callable[[], float] = random.random) -> float:
    base = min(30 * 2 ** (attempt - 1), 3600)
    return base * (1 + 0.2 * (2 * rng() - 1))


@dataclass(frozen=True)
class AttemptResult:
    status: str  # delivered | pending | failed | skipped
    attempts: int = 0
    retry_in: float | None = None
    status_code: int | None = None


async def attempt_delivery(
    session_factory: async_sessionmaker[AsyncSession], delivery_id, client: httpx.AsyncClient,
    *, rng: Callable[[], float] = random.random,
) -> AttemptResult:
    s = get_settings()
    delivery_id = uuid.UUID(str(delivery_id))
    async with session_factory() as session:
        d = (
            await session.execute(
                select(WebhookDelivery)
                .where(WebhookDelivery.id == delivery_id, WebhookDelivery.status == "pending")
                .with_for_update(skip_locked=True)
            )
        ).scalar_one_or_none()
        if d is None:  # delivered, failed, missing, or being attempted by another worker
            return AttemptResult("skipped")
        endpoint = await session.get(WebhookEndpoint, d.endpoint_id)
        event = await session.get(OutboxEvent, d.event_id)
        now = datetime.now(timezone.utc)
        d.attempts += 1

        def finish(status, *, code=None, error=None, retry_in=None) -> AttemptResult:
            d.status, d.last_status_code = status, code
            d.last_error = error[:500] if error else None
            d.next_attempt_at = now + timedelta(seconds=retry_in) if retry_in else None
            d.delivered_at = now if status == "delivered" else None
            return AttemptResult(status, d.attempts, retry_in, code)

        def retry_or_fail(code, error) -> AttemptResult:
            if d.attempts >= s.webhook_max_attempts:
                return finish("failed", code=code, error=error)
            return finish("pending", code=code, error=error, retry_in=backoff_seconds(d.attempts, rng))

        if endpoint is None or endpoint.deleted_at is not None or not endpoint.is_active:
            result = finish("failed", error="endpoint inactive or removed")
        else:
            try:  # re-validate on every attempt: DNS may have changed since registration
                await asyncio.to_thread(validate_webhook_url, endpoint.url)
            except UnsafeWebhookURL as exc:
                result = finish("failed", error=f"blocked: {exc}")
            else:
                body = json.dumps(
                    {"id": str(event.id), "type": event.event_type,
                     "created_at": event.created_at.isoformat(), "data": event.payload},
                    separators=(",", ":"), sort_keys=True,
                ).encode()
                headers = {
                    "Content-Type": "application/json",
                    "User-Agent": "SeatSync-Webhooks/1.0",
                    "X-SeatSync-Event": event.event_type,
                    "X-SeatSync-Event-Id": str(event.id),
                    "X-SeatSync-Delivery": str(d.id),
                    SIGNATURE_HEADER: sign(endpoint.secret, body, int(time.time())),
                }
                try:
                    resp = await client.post(endpoint.url, content=body, headers=headers)
                except httpx.HTTPError as exc:
                    result = retry_or_fail(None, type(exc).__name__)
                else:
                    code = resp.status_code
                    if 200 <= code < 300:
                        result = finish("delivered", code=code)
                    elif code in (408, 429) or code >= 500:
                        result = retry_or_fail(code, f"HTTP {code}")
                    else:
                        note = " (redirects are not followed)" if 300 <= code < 400 else ""
                        result = finish("failed", code=code, error=f"HTTP {code}{note}")
        await session.commit()
        return result


async def redrive_deliveries(
    session_factory: async_sessionmaker[AsyncSession], enqueue_delivery: Callable[[str], object],
    *, limit: int = 200,
) -> int:
    """Enqueue deliveries that are due (retry time passed) or whose first enqueue was lost."""
    now = datetime.now(timezone.utc)
    async with session_factory() as session:
        ids = (
            await session.scalars(
                select(WebhookDelivery.id).where(
                    WebhookDelivery.status == "pending",
                    or_(
                        and_(WebhookDelivery.next_attempt_at.is_not(None), WebhookDelivery.next_attempt_at <= now),
                        and_(WebhookDelivery.next_attempt_at.is_(None),
                             WebhookDelivery.created_at <= now - timedelta(seconds=60)),
                    ),
                ).limit(limit)
            )
        ).all()
    for delivery_id in ids:
        enqueue_delivery(str(delivery_id))
    return len(ids)


# ---------- admin operations ----------
async def _get_endpoint(session: AsyncSession, endpoint_id: uuid.UUID) -> WebhookEndpoint:
    ep = await session.scalar(
        select(WebhookEndpoint).where(WebhookEndpoint.id == endpoint_id, WebhookEndpoint.deleted_at.is_(None))
    )
    if ep is None:
        raise WebhookNotFound()
    return ep


async def _check_url(url: str) -> None:
    try:
        await asyncio.to_thread(validate_webhook_url, url)
    except UnsafeWebhookURL as exc:
        raise InvalidWebhookUrl(str(exc)) from exc


async def create_endpoint(session: AsyncSession, actor: User, url: str, event_types: list[str],
                          ip: str | None) -> WebhookEndpoint:
    await _check_url(url)
    ep = WebhookEndpoint(url=url, secret=generate_secret(),
                         event_types=list(dict.fromkeys(event_types)), created_by=actor.id)
    session.add(ep)
    await session.flush()
    await record_audit(session, actor_id=actor.id, action="webhook.created", entity_type="webhook",
                       entity_id=ep.id, details={"url": url, "events": ep.event_types}, ip=ip)
    await session.commit()
    return ep


async def list_endpoints(session: AsyncSession) -> list[WebhookEndpoint]:
    return list((await session.scalars(
        select(WebhookEndpoint).where(WebhookEndpoint.deleted_at.is_(None))
        .order_by(WebhookEndpoint.created_at.desc())
    )).all())


async def update_endpoint(session: AsyncSession, actor: User, endpoint_id: uuid.UUID,
                          is_active: bool | None, event_types: list[str] | None, ip: str | None):
    ep = await _get_endpoint(session, endpoint_id)
    if is_active is not None:
        ep.is_active = is_active
    if event_types is not None:
        ep.event_types = list(dict.fromkeys(event_types))
    await session.flush()
    await record_audit(session, actor_id=actor.id, action="webhook.updated", entity_type="webhook",
                       entity_id=ep.id, details={"is_active": ep.is_active, "events": ep.event_types}, ip=ip)
    await session.commit()
    await session.refresh(ep)
    return ep


async def delete_endpoint(session: AsyncSession, actor: User, endpoint_id: uuid.UUID, ip: str | None) -> None:
    ep = await _get_endpoint(session, endpoint_id)
    ep.deleted_at = datetime.now(timezone.utc)
    await record_audit(session, actor_id=actor.id, action="webhook.deleted", entity_type="webhook",
                       entity_id=ep.id, ip=ip)
    await session.commit()


async def list_deliveries(session: AsyncSession, endpoint_id: uuid.UUID, limit: int, offset: int) -> dict:
    await _get_endpoint(session, endpoint_id)
    total = await session.scalar(
        select(func.count()).select_from(WebhookDelivery).where(WebhookDelivery.endpoint_id == endpoint_id))
    rows = (await session.execute(
        select(WebhookDelivery, OutboxEvent.event_type)
        .join(OutboxEvent, OutboxEvent.id == WebhookDelivery.event_id)
        .where(WebhookDelivery.endpoint_id == endpoint_id)
        .order_by(WebhookDelivery.created_at.desc(), WebhookDelivery.id)
        .limit(limit).offset(offset)
    )).all()
    items = [
        {"id": d.id, "event_id": d.event_id, "event_type": etype, "status": d.status,
         "attempts": d.attempts, "last_status_code": d.last_status_code, "last_error": d.last_error,
         "next_attempt_at": d.next_attempt_at, "delivered_at": d.delivered_at, "created_at": d.created_at}
        for d, etype in rows
    ]
    return {"items": items, "total": total or 0, "limit": limit, "offset": offset}
