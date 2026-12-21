from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


async def record_audit(
    session: AsyncSession, *, actor_id, action: str, entity_type: str,
    entity_id, details: dict | None = None, ip: str | None = None,
) -> None:
    """Adds an audit row to the caller's transaction (no commit)."""
    session.add(AuditLog(
        actor_id=actor_id, action=action, entity_type=entity_type,
        entity_id=str(entity_id), details=details or {}, ip_address=ip,
    ))
