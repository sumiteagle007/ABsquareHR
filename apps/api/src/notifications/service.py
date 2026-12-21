"""Event-Driven In-App & Amazon SES Email Notification Dispatcher (ST-706)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.core.exceptions import NotFoundError
from src.notifications.models import Notification


class NotificationItemResponse(BaseModel):
    id: uuid.UUID
    channel: str
    event_type: str
    title: str
    body: str
    payload: dict[str, Any]
    read_at: datetime | None
    delivery_status: str
    created_at: datetime


class NotificationFeedResponse(BaseModel):
    items: list[NotificationItemResponse]
    unread_count: int


async def dispatch_notification(
    *,
    session: AsyncSession,
    tenant_id: uuid.UUID,
    recipient_membership_id: uuid.UUID,
    event_type: str,
    title: str,
    body: str,
    payload: dict[str, Any] | None = None,
    send_email: bool = False,
) -> Notification:
    """Create an in-app notification and optionally queue an SES email delivery record."""
    in_app = Notification(
        tenant_id=tenant_id,
        recipient_membership_id=recipient_membership_id,
        channel="in_app",
        event_type=event_type,
        title=title[:200],
        body=body,
        payload_jsonb=payload or {},
        delivery_status="sent",
    )
    session.add(in_app)

    if send_email:
        email_rec = Notification(
            tenant_id=tenant_id,
            recipient_membership_id=recipient_membership_id,
            channel="email",
            event_type=event_type,
            title=title[:200],
            body=body,
            payload_jsonb=payload or {},
            delivery_status="queued",
        )
        session.add(email_rec)

    await session.flush()
    return in_app


async def list_my_notifications(
    session: AsyncSession,
    ctx: TenantContext,
    *,
    unread_only: bool = False,
    limit: int = 50,
) -> NotificationFeedResponse:
    stmt = (
        select(Notification)
        .where(
            Notification.tenant_id == ctx.tenant_id,
            Notification.recipient_membership_id == ctx.membership_id,
            Notification.channel == "in_app",
        )
        .order_by(Notification.created_at.desc())
        .limit(max(1, min(limit, 100)))
    )
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))
    rows = (await session.execute(stmt)).scalars().all()

    unread_rows = (
        await session.execute(
            select(Notification.id).where(
                Notification.tenant_id == ctx.tenant_id,
                Notification.recipient_membership_id == ctx.membership_id,
                Notification.channel == "in_app",
                Notification.read_at.is_(None),
            )
        )
    ).scalars().all()

    return NotificationFeedResponse(
        items=[
            NotificationItemResponse(
                id=n.id,
                channel=n.channel,
                event_type=n.event_type,
                title=n.title,
                body=n.body,
                payload=dict(n.payload_jsonb or {}),
                read_at=n.read_at,
                delivery_status=n.delivery_status,
                created_at=n.created_at,
            )
            for n in rows
        ],
        unread_count=len(unread_rows),
    )


async def mark_notification_read(
    session: AsyncSession, ctx: TenantContext, notification_id: uuid.UUID
) -> NotificationItemResponse:
    notif = (
        await session.execute(
            select(Notification).where(
                Notification.tenant_id == ctx.tenant_id,
                Notification.id == notification_id,
                Notification.recipient_membership_id == ctx.membership_id,
            )
        )
    ).scalar_one_or_none()
    if notif is None:
        raise NotFoundError("Notification not found.")
    if notif.read_at is None:
        notif.read_at = datetime.now(UTC)
        await session.flush()
    return NotificationItemResponse(
        id=notif.id,
        channel=notif.channel,
        event_type=notif.event_type,
        title=notif.title,
        body=notif.body,
        payload=dict(notif.payload_jsonb or {}),
        read_at=notif.read_at,
        delivery_status=notif.delivery_status,
        created_at=notif.created_at,
    )


async def mark_all_notifications_read(session: AsyncSession, ctx: TenantContext) -> int:
    rows = (
        await session.execute(
            select(Notification).where(
                Notification.tenant_id == ctx.tenant_id,
                Notification.recipient_membership_id == ctx.membership_id,
                Notification.channel == "in_app",
                Notification.read_at.is_(None),
            )
        )
    ).scalars().all()
    now = datetime.now(UTC)
    for n in rows:
        n.read_at = now
    await session.flush()
    return len(rows)
