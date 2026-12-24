"""RCM client catalog, SOW targets, daily production sheets, aux logs, and audit trail."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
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


class RcmClient(TenantScopedMixin, Base):
    """US RCM client / account catalog. Distinct from SSO client_id."""

    __tablename__ = "rcm_clients"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_rcm_clients_tenant_id"),
        UniqueConstraint("tenant_id", "normalized_name", name="uq_rcm_clients_tenant_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(200), nullable=False)
    specialty: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))


class SowMaster(TenantScopedMixin, Base):
    """End-to-end US RCM statement-of-work catalog."""

    __tablename__ = "sow_master"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_sow_master_tenant_id"),
        UniqueConstraint("tenant_id", "normalized_name", name="uq_sow_master_tenant_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    rcm_phase: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(200), nullable=False)
    uom: Mapped[str] = mapped_column(String(32), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))


class SowTarget(TenantScopedMixin, Base):
    """Effective-dated hourly target. NULL rcm_client_id is the global default."""

    __tablename__ = "sow_targets"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_sow_targets_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "sow_id"], ["sow_master.tenant_id", "sow_master.id"], name="fk_sow_target_sow"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "rcm_client_id"],
            ["rcm_clients.tenant_id", "rcm_clients.id"],
            name="fk_sow_target_client",
        ),
        CheckConstraint("hourly_target > 0", name="ck_sow_target_hourly_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    sow_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    rcm_client_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    hourly_target: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)


class EmployeeSowAssignment(TenantScopedMixin, Base):
    """Many-to-many mapping of an employee to SOWs and optional RCM clients."""

    __tablename__ = "employee_sow_assignments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_emp_sow_assign_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_emp_sow_assign_emp"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "sow_id"], ["sow_master.tenant_id", "sow_master.id"], name="fk_emp_sow_assign_sow"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "rcm_client_id"],
            ["rcm_clients.tenant_id", "rcm_clients.id"],
            name="fk_emp_sow_assign_client",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    sow_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    rcm_client_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)


class DailyProductionSheet(TenantScopedMixin, Base):
    """One production header per employee per duty work_date."""

    __tablename__ = "daily_production_sheets"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_daily_prod_sheet_tenant_id"),
        UniqueConstraint("tenant_id", "employee_id", "work_date", name="uq_daily_prod_sheet_emp_date"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_daily_prod_sheet_emp"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "shift_id"], ["shifts.tenant_id", "shifts.id"], name="fk_daily_prod_sheet_shift"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    shift_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    worked_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    break_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    training_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    downtime_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    net_productive_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    total_earned_mins: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00"), server_default=text("0")
    )
    expected_net_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    raw_efficiency_pct: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    adjusted_efficiency_pct: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    utilization_pct: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    is_provisional: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    unassigned_shift: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="DRAFT", server_default=text("'DRAFT'")
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_payroll_locked: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    day_tag: Mapped[str] = mapped_column(String(32), nullable=False, default="NONE", server_default=text("'NONE'"))


class DailyProductionItem(TenantScopedMixin, Base):
    """One SOW quantity line on a daily production sheet."""

    __tablename__ = "daily_production_items"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_daily_prod_item_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "sheet_id"],
            ["daily_production_sheets.tenant_id", "daily_production_sheets.id"],
            name="fk_daily_prod_item_sheet",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "sow_id"], ["sow_master.tenant_id", "sow_master.id"], name="fk_daily_prod_item_sow"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "rcm_client_id"],
            ["rcm_clients.tenant_id", "rcm_clients.id"],
            name="fk_daily_prod_item_client",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    sheet_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    sow_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    rcm_client_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    target_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    submitted_qty: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default=text("0")
    )
    rejected_qty: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default=text("0")
    )
    approved_qty: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    earned_mins: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00"), server_default=text("0")
    )


class DailyAuxLog(TenantScopedMixin, Base):
    """Structured training or downtime minutes for a production sheet."""

    __tablename__ = "daily_aux_logs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_daily_aux_log_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "sheet_id"],
            ["daily_production_sheets.tenant_id", "daily_production_sheets.id"],
            name="fk_daily_aux_log_sheet",
        ),
        CheckConstraint("minutes > 0", name="ck_daily_aux_minutes_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    sheet_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    aux_type: Mapped[str] = mapped_column(String(16), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(32), nullable=False)
    minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    start_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ticket_ref: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="PENDING", server_default=text("'PENDING'")
    )


class SowAuditLog(Base):
    """Append-only SOW, client, and target change trail."""

    __tablename__ = "sow_audit_logs"
    __table_args__ = (UniqueConstraint("tenant_id", "id", name="uq_sow_audit_logs_tenant_id"),)

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(16), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    old_value: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    new_value: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )
