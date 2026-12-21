"""SQLAlchemy 2.0 ORM models for Version 2 AI HR Co-Pilot & Human-Confirmed Drafts (ST-806)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.core.models import Base, TenantScopedMixin, uuid7


class AiConversation(TenantScopedMixin, Base):
    """Tenant- & membership-isolated AI Co-Pilot session thread."""

    __tablename__ = "ai_conversations"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_ai_conversations_tenant_id"),
        Index("ix_ai_conversations_tenant_member", "tenant_id", "membership_id"),
        ForeignKeyConstraint(
            ["tenant_id", "membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_ai_conv_membership",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    membership_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    context_module: Mapped[str] = mapped_column(
        String(48), nullable=False, default="general", server_default=text("'general'")
    )


class AiMessage(TenantScopedMixin, Base):
    """PII-redacted AI message with citations, validated report filters & guardrail audit state."""

    __tablename__ = "ai_messages"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_ai_messages_tenant_id"),
        CheckConstraint("role IN ('user', 'assistant')", name="ck_ai_message_role"),
        Index("ix_ai_messages_tenant_conv", "tenant_id", "conversation_id"),
        ForeignKeyConstraint(
            ["tenant_id", "conversation_id"],
            ["ai_conversations.tenant_id", "ai_conversations.id"],
            name="fk_ai_msg_conversation",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_ai_msg_membership",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    membership_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    intent_code: Mapped[str] = mapped_column(
        String(48), nullable=False, default="general", server_default=text("'general'")
    )
    redacted_content: Mapped[str] = mapped_column(Text, nullable=False)
    structured_payload_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    guardrail_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="allowed", server_default=text("'allowed'")
    )


class AiDraftProposal(TenantScopedMixin, Base):
    """Human-in-the-Loop AI communication draft requiring explicit human confirmation to publish."""

    __tablename__ = "ai_draft_proposals"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_ai_draft_proposals_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "conversation_id"],
            ["ai_conversations.tenant_id", "ai_conversations.id"],
            name="fk_ai_draft_conversation",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "created_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_ai_draft_creator",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "confirmed_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_ai_draft_confirmer",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    created_by_membership_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    confirmed_by_membership_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    draft_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="announcement", server_default=text("'announcement'")
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    target_scope_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: {"scope": "all"},
        server_default=text("'{\"scope\":\"all\"}'::jsonb"),
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending_confirmation",
        server_default=text("'pending_confirmation'"),
    )
    published_entity_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
