"""Attendance, Shifts, Policies, Holiday Calendars, Biometric API Keys & Punches."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.core.models import Base, TenantScopedMixin, uuid7


class Shift(TenantScopedMixin, Base):
    """Fixed or Night cross-midnight shift configuration."""

    __tablename__ = "shifts"
    __table_args__ = (UniqueConstraint("tenant_id", "id", name="uq_shifts_tenant_id"),)

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    is_night_shift: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    grace_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=15, server_default=text("15"))
    min_full_day_mins: Mapped[int] = mapped_column(
        Integer, nullable=False, default=480, server_default=text("480")
    )
    min_half_day_mins: Mapped[int] = mapped_column(
        Integer, nullable=False, default=240, server_default=text("240")
    )
    ot_eligible: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    ot_threshold_mins: Mapped[int] = mapped_column(
        Integer, nullable=False, default=30, server_default=text("30")
    )
    ot_multiplier: Mapped[Decimal] = mapped_column(
        Numeric(4, 2), nullable=False, default=Decimal("1.50"), server_default=text("1.50")
    )
    early_in_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=120, server_default=text("120"))
    late_out_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=240, server_default=text("240"))
    punch_debounce_mins: Mapped[int] = mapped_column(
        Integer, nullable=False, default=2, server_default=text("2")
    )
    standard_break_mins: Mapped[int] = mapped_column(
        Integer, nullable=False, default=60, server_default=text("60")
    )


class AttendancePolicy(TenantScopedMixin, Base):
    """Configurable policy cascade (employee > dept > branch > company)."""

    __tablename__ = "attendance_policies"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "shift_id"], ["shifts.tenant_id", "shifts.id"], name="fk_att_policy_shift"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    scope_level: Mapped[str] = mapped_column(String(32), nullable=False)
    scope_ref_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    shift_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    punch_pairing_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="first_last", server_default=text("'first_last'")
    )
    late_penalty_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    weekly_off_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: {"days": ["SUN"]},
        server_default=text("'{\"days\": [\"SUN\"]}'::jsonb"),
    )
    ot_rules_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    max_monthly_regularizations: Mapped[int] = mapped_column(
        Integer, nullable=False, default=3, server_default=text("3")
    )
    web_strict_punch_window: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )


class HolidayCalendar(TenantScopedMixin, Base):
    """Branch or company-wide holiday calendar."""

    __tablename__ = "holiday_calendars"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "branch_id"], ["branches.tenant_id", "branches.id"], name="fk_holiday_branch"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    branch_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    holiday_date: Mapped[date] = mapped_column(Date, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    is_optional: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )


class BiometricApiKey(TenantScopedMixin, Base):
    """Scoped device push key for external biometric integration bridge."""

    __tablename__ = "biometric_api_keys"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "branch_id"], ["branches.tenant_id", "branches.id"], name="fk_bio_key_branch"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    device_id: Mapped[str] = mapped_column(String(100), nullable=False)
    key_hash: Mapped[str] = mapped_column(Text, nullable=False)
    allowed_ips_jsonb: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AttendancePunch(Base):
    """Immutable raw punch record with deduplication across web/PWA/CSV/API."""

    __tablename__ = "attendance_punches"
    __table_args__ = (
        UniqueConstraint("tenant_id", "employee_id", "punch_time_utc", "source", name="uq_att_punch_dedup"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_att_punch_emp"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    punch_time_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    server_received_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )
    clock_drift_mins: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    is_offline_synced: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="verified", server_default=text("'verified'")
    )
    punch_type: Mapped[str] = mapped_column(String(16), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    device_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    lat: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    lng: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    selfie_s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_wfh: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    work_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    shift_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    outside_window: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    unassigned_shift: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )


class AttendanceDaily(TenantScopedMixin, Base):
    """Computed daily attendance record (locked at payroll cutoff)."""

    __tablename__ = "attendance_daily"
    __table_args__ = (
        UniqueConstraint("tenant_id", "employee_id", "work_date", name="uq_att_daily_emp_date"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_att_daily_emp"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "shift_id"], ["shifts.tenant_id", "shifts.id"], name="fk_att_daily_shift"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    shift_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    worked_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    late_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    ot_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    is_locked: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )


class AttendanceRegularization(TenantScopedMixin, Base):
    """Missing punch / timing correction request."""

    __tablename__ = "attendance_regularizations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_att_reg_emp"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    requested_in: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    requested_out: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    approval_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", server_default=text("'pending'")
    )


class EmployeeBreak(TenantScopedMixin, Base):
    """One employee break session with start, end, and calculated duration."""

    __tablename__ = "employee_breaks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_employee_breaks_emp",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    close_reason: Mapped[str | None] = mapped_column(String(32), nullable=True)


class EmployeeShiftAssignment(TenantScopedMixin, Base):
    """Effective-dated standing shift for one employee."""

    __tablename__ = "employee_shift_assignments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_emp_shift_assign_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_emp_shift_assign_emp",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "shift_id"],
            ["shifts.tenant_id", "shifts.id"],
            name="fk_emp_shift_assign_shift",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    shift_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)


class OnDutyRequest(TenantScopedMixin, Base):
    """Official on-duty request for a day worked away from the usual punch location."""

    __tablename__ = "od_requests"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_od_req_emp"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    approval_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", server_default=text("'pending'")
    )
