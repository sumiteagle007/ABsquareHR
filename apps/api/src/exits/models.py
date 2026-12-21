"""ORM model for Exit Management & Full & Final Settlement records."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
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


class ExitRequest(TenantScopedMixin, Base):
    """Employee separation record tracking notice period, buyout/shortfall, F&F & LWD revocation."""

    __tablename__ = "exit_requests"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_exit_requests_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_exit_req_employee",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "fnf_payroll_item_id"],
            ["payroll_items.tenant_id", "payroll_items.id"],
            name="fk_exit_req_fnf_item",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    separation_type: Mapped[str] = mapped_column(String(32), nullable=False)
    initiated_by_role: Mapped[str] = mapped_column(
        String(24), nullable=False, default="hr", server_default=text("'hr'")
    )
    resignation_date: Mapped[date] = mapped_column(Date, nullable=False)
    notice_period_days: Mapped[int] = mapped_column(
        Integer, nullable=False, default=30, server_default=text("30")
    )
    calculated_lwd: Mapped[date] = mapped_column(Date, nullable=False)
    approved_lwd: Mapped[date | None] = mapped_column(Date, nullable=True)
    notice_buyout_days: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    notice_shortfall_days: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    encashable_leave_days: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="initiated", server_default=text("'initiated'")
    )
    fnf_payroll_item_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    fnf_summary_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    access_revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
