import uuid

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.db.session import get_session
from app.models import User
from app.schemas.webhooks import (
    DeliveryPage, WebhookCreate, WebhookCreated, WebhookOut, WebhookUpdate,
)
from app.services import webhooks as svc

router = APIRouter(prefix="/admin/webhooks", tags=["webhooks"], dependencies=[Depends(require_admin)])


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post("", response_model=WebhookCreated, status_code=201)
async def create_webhook(body: WebhookCreate, request: Request, admin: User = Depends(require_admin),
                         session: AsyncSession = Depends(get_session)):
    return await svc.create_endpoint(session, admin, body.url, body.event_types, _ip(request))


@router.get("", response_model=list[WebhookOut])
async def list_webhooks(session: AsyncSession = Depends(get_session)):
    return await svc.list_endpoints(session)


@router.patch("/{webhook_id}", response_model=WebhookOut)
async def update_webhook(webhook_id: uuid.UUID, body: WebhookUpdate, request: Request,
                         admin: User = Depends(require_admin),
                         session: AsyncSession = Depends(get_session)):
    return await svc.update_endpoint(session, admin, webhook_id, body.is_active,
                                     body.event_types, _ip(request))


@router.delete("/{webhook_id}", status_code=204, response_class=Response)
async def delete_webhook(webhook_id: uuid.UUID, request: Request, admin: User = Depends(require_admin),
                         session: AsyncSession = Depends(get_session)):
    await svc.delete_endpoint(session, admin, webhook_id, _ip(request))
    return Response(status_code=204)


@router.get("/{webhook_id}/deliveries", response_model=DeliveryPage)
async def list_deliveries(webhook_id: uuid.UUID, limit: int = Query(20, ge=1, le=100),
                          offset: int = Query(0, ge=0), session: AsyncSession = Depends(get_session)):
    return await svc.list_deliveries(session, webhook_id, limit, offset)
