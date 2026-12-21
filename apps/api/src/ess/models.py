"""ORM models for ESS Profile Change Requests, Announcements, Policies & HR Queries."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.core.models import Base, TenantScopedMixin, uuid7


class EmployeeProfileChangeRequest(TenantScopedMixin, Base):
    """Approval-gated ESS edit requests for sensitive fields (bank, PAN, legal name)."""

    __tablename__ = "employee_profile_change_requests"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_emp_profile_chg_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_prof_chg_employee",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "reviewed_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_prof_chg_reviewer",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    field_group: Mapped[str] = mapped_column(String(48), nullable=False)
    proposed_values_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    supporting_doc_s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", server_default=text("'pending'")
    )
    reviewed_by_membership_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)


class Announcement(TenantScopedMixin, Base):
    """Targeted company announcement scoped by All / Entity / Branch / Dept."""

    __tablename__ = "announcements"
    __table_args__ = (UniqueConstraint("tenant_id", "id", name="uq_announcements_tenant_id"),)

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    target_scope_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: {"scope": "all"},
        server_default=text("'{\"scope\":\"all\"}'::jsonb"),
    )
    is_pinned: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PolicyDocument(TenantScopedMixin, Base):
    """Company policy / SOP with optional mandatory read-acknowledgment tracking."""

    __tablename__ = "policies"
    __table_args__ = (UniqueConstraint("tenant_id", "id", name="uq_policies_tenant_id"),)

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(
        String(64), nullable=False, default="hr_policy", server_default=text("'hr_policy'")
    )
    version_label: Mapped[str] = mapped_column(
        String(32), nullable=False, default="v1.0", server_default=text("'v1.0'")
    )
    content_or_s3_key: Mapped[str] = mapped_column(Text, nullable=False)
    target_scope_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: {"scope": "all"},
        server_default=text("'{\"scope\":\"all\"}'::jsonb"),
    )
    requires_ack: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )


class PolicyAcknowledgment(Base):
    """Timestamped employee policy acknowledgment record."""

    __tablename__ = "policy_acknowledgments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "policy_id", "employee_id", name="uq_policy_ack_emp"),
        ForeignKeyConstraint(
            ["tenant_id", "policy_id"],
            ["policies.tenant_id", "policies.id"],
            name="fk_pol_ack_policy",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_pol_ack_employee",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    policy_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    acknowledged_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)


class HrQuery(TenantScopedMixin, Base):
    """Lightweight categorized HR query ticket (Open -> In Progress -> Resolved)."""

    __tablename__ = "hr_queries"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_hr_queries_tenant_id"),
        UniqueConstraint("tenant_id", "ticket_no", name="uq_hr_queries_ticket_no"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_hr_query_employee",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "assigned_to_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_hr_query_assignee",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    assigned_to_membership_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    ticket_no: Mapped[str] = mapped_column(String(32), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="open", server_default=text("'open'")
    )
    messages_jsonb: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
