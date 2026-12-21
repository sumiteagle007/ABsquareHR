"""ORM models for Expense Categories, Claims & Line Items."""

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


class ExpenseCategory(TenantScopedMixin, Base):
    """Configurable expense category with per-claim, monthly & receipt thresholds."""

    __tablename__ = "expense_categories"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_expense_categories_tenant_id"),
        UniqueConstraint("tenant_id", "code", name="uq_expense_categories_code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    max_per_claim: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    max_monthly: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    receipt_required_above: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    hard_block_over_limit: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    grade_limits_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )


class ExpenseClaim(TenantScopedMixin, Base):
    """Employee expense reimbursement claim routed Manager -> Finance -> Payroll / Off-Cycle."""

    __tablename__ = "expense_claims"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_expense_claims_tenant_id"),
        UniqueConstraint("tenant_id", "claim_number", name="uq_expense_claims_number"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_exp_claim_emp",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "payroll_run_id"],
            ["payroll_runs.tenant_id", "payroll_runs.id"],
            name="fk_exp_claim_run",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "disbursement_batch_id"],
            ["disbursement_batches.tenant_id", "disbursement_batches.id"],
            name="fk_exp_claim_batch",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    claim_number: Mapped[str] = mapped_column(String(48), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    approved_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="submitted", server_default=text("'submitted'")
    )
    payout_mode: Mapped[str] = mapped_column(
        String(24), nullable=False, default="payroll", server_default=text("'payroll'")
    )
    payroll_run_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    disbursement_batch_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    policy_warnings_jsonb: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)


class ExpenseClaimItem(Base):
    """Individual receipted expense line item inside a claim."""

    __tablename__ = "expense_claim_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "claim_id"],
            ["expense_claims.tenant_id", "expense_claims.id"],
            name="fk_exp_item_claim",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "category_id"],
            ["expense_categories.tenant_id", "expense_categories.id"],
            name="fk_exp_item_cat",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    claim_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    category_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    approved_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    receipt_s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_duplicate_flagged: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )
