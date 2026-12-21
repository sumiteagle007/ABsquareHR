"""ApprovalWorkflow, runtime ApprovalInstance (with workflow_version pin) & Step Actions."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.core.models import Base, TenantScopedMixin, uuid7


class ApprovalWorkflow(TenantScopedMixin, Base):
    """Configurable approval workflow template (versioned so edits never break in-flight items)."""

    __tablename__ = "approval_workflows"
    __table_args__ = (UniqueConstraint("tenant_id", "id", name="uq_approval_workflows_tenant_id"),)

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    module: Mapped[str] = mapped_column(String(48), nullable=False)
    workflow_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    conditions_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    steps_jsonb: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    sla_escalation_hours: Mapped[int] = mapped_column(
        Integer, nullable=False, default=48, server_default=text("48")
    )
    delegation_rules_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )


class ApprovalInstance(TenantScopedMixin, Base):
    """Polymorphic runtime approval state pinned to workflow_version (BUG-006)."""

    __tablename__ = "approval_instances"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_approval_instances_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "workflow_id"],
            ["approval_workflows.tenant_id", "approval_workflows.id"],
            name="fk_app_inst_workflow",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "requester_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_app_inst_requester",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "assigned_approver_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_app_inst_approver",
        ),
        Index(
            "uq_approval_pending_entity",
            "tenant_id",
            "entity_type",
            "entity_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
        Index(
            "ix_approval_inbox_pending",
            "tenant_id",
            "assigned_approver_membership_id",
            "status",
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    workflow_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    requester_membership_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), nullable=False
    )
    current_step: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    assigned_approver_membership_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), nullable=False
    )
    sla_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", server_default=text("'pending'")
    )


class ApprovalStepAction(Base):
    """Immutable log of each approval, rejection, or delegation step."""

    __tablename__ = "approval_step_actions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "instance_id"],
            ["approval_instances.tenant_id", "approval_instances.id"],
            name="fk_app_action_instance",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "approver_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_app_action_approver",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "delegated_to_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_app_action_delegate",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    instance_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    step_no: Mapped[int] = mapped_column(Integer, nullable=False)
    approver_membership_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    delegated_to_membership_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    acted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )
