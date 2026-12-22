"""FastAPI router for In-App Notifications."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.identity.dependencies import get_current_context, get_tenant_db
from src.notifications import service
from src.notifications.service import NotificationFeedResponse, NotificationItemResponse

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=NotificationFeedResponse)
async def get_my_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=100),
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> NotificationFeedResponse:
    return await service.list_my_notifications(
        session, ctx, unread_only=unread_only, limit=limit
    )


@router.post("/{notification_id}/read", response_model=NotificationItemResponse)
async def read_single_notification(
    notification_id: uuid.UUID,
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> NotificationItemResponse:
    return await service.mark_notification_read(session, ctx, notification_id)


@router.post("/read-all")
async def read_all_notifications(
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, int]:
    marked = await service.mark_all_notifications_read(session, ctx)
    return {"marked_read": marked}
