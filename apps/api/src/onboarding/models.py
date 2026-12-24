"""ORM models for Pre-Joiners, Onboarding Tasks, Assets, Disciplinary, Rosters & Clearances."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.core.models import Base, TenantScopedMixin, uuid7


class PreJoiner(TenantScopedMixin, Base):
    """Candidate pre-joining KYC portal record convertible to an active Employee."""

    __tablename__ = "pre_joiners"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_pre_joiners_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_pj_entity",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "branch_id"], ["branches.tenant_id", "branches.id"], name="fk_pj_branch"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "dept_id"], ["departments.tenant_id", "departments.id"], name="fk_pj_dept"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "designation_id"],
            ["designations.tenant_id", "designations.id"],
            name="fk_pj_desig",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "converted_employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_pj_employee",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    branch_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    dept_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    designation_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    expected_doj: Mapped[date] = mapped_column(Date, nullable=False)
    portal_token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    token_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="invited", server_default=text("'invited'")
    )
    invite_email_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", server_default=text("'pending'")
    )
    invite_email_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    invite_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_data_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    converted_employee_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )


class OnboardingTask(TenantScopedMixin, Base):
    """Cross-functional employee onboarding checklist item (HR, IT, Manager, Employee)."""

    __tablename__ = "onboarding_tasks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_onb_task_emp",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "assigned_to_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_onb_task_assignee",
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
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AssetType(TenantScopedMixin, Base):
    """Configurable asset catalogue used when issuing company assets."""

    __tablename__ = "asset_types"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_asset_types_tenant_id"),
        UniqueConstraint("tenant_id", "code", name="uq_asset_types_tenant_code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )


class EmployeeAsset(TenantScopedMixin, Base):
    """Assigned company asset register (laptop, ID card, phone) linked to exit recovery."""

    __tablename__ = "employee_assets"
    __table_args__ = (
        UniqueConstraint("tenant_id", "serial_no", name="uq_employee_assets_tenant_serial"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_emp_asset_emp",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(64), nullable=False)
    serial_no: Mapped[str] = mapped_column(String(120), nullable=False)
    issued_date: Mapped[date] = mapped_column(Date, nullable=False)
    returned_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    return_condition: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="issued", server_default=text("'issued'")
    )


class EmployeeDisciplinaryRecord(TenantScopedMixin, Base):
    """Strictly HR-Head / Company-Owner restricted compliance & disciplinary record."""

    __tablename__ = "employee_disciplinary_records"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_disc_emp",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "recorded_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_disc_recorder",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    recorded_by_membership_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    record_type: Mapped[str] = mapped_column(String(32), nullable=False)
    incident_date: Mapped[date] = mapped_column(Date, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="open", server_default=text("'open'")
    )


class ShiftRoster(TenantScopedMixin, Base):
    """Bulk rotational shift assignment per employee per roster date (BUG-004)."""

    __tablename__ = "shift_rosters"
    __table_args__ = (
        UniqueConstraint("tenant_id", "employee_id", "roster_date", name="uq_shift_roster_emp_date"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_roster_emp",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "shift_id"], ["shifts.tenant_id", "shifts.id"], name="fk_roster_shift"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    shift_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    roster_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_weekly_off: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )


class ExitClearance(TenantScopedMixin, Base):
    """Parallel departmental exit clearance sign-off (Manager, IT, Finance, HR)."""

    __tablename__ = "exit_clearances"
    __table_args__ = (
        UniqueConstraint("tenant_id", "exit_request_id", "department", name="uq_exit_clearance_dept"),
        ForeignKeyConstraint(
            ["tenant_id", "exit_request_id"],
            ["exit_requests.tenant_id", "exit_requests.id"],
            name="fk_exit_clr_req",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "approver_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_exit_clr_approver",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    exit_request_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    department: Mapped[str] = mapped_column(String(32), nullable=False)
    approver_membership_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", server_default=text("'pending'")
    )
    recovery_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    acted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CustomFieldDefinition(TenantScopedMixin, Base):
    """No-code admin custom field schema validated against custom_fields_jsonb."""

    __tablename__ = "custom_field_definitions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "entity_type", "field_key", name="uq_custom_field_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    field_key: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    field_type: Mapped[str] = mapped_column(String(24), nullable=False)
    options_jsonb: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    is_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )


class LetterTemplate(TenantScopedMixin, Base):
    """Branded HTML/Jinja2 HR letter template (Appointment, Relieving, Experience, Increment)."""

    __tablename__ = "letter_templates"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "legal_entity_id", "template_code", name="uq_letter_tpl_code"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_letter_tpl_entity",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    template_code: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    body_template: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
