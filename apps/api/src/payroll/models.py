"""ORM models for Payroll, Effective-Dated Statutory Rules, 2-Stage Lock, Holds & ESS Tax."""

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


class StatutoryRulePack(Base):
    """Platform-owned jurisdiction statutory rule pack (EPF, ESI, PT, LWF, TDS, GRATUITY)."""

    __tablename__ = "statutory_rule_packs"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    country_code: Mapped[str] = mapped_column(
        String(8), nullable=False, default="IN", server_default=text("'IN'")
    )
    state_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    rule_type: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )


class StatutoryRuleVersion(Base):
    """Effective-dated versioned rules & rounding config validated by CA before publishing."""

    __tablename__ = "statutory_rule_versions"
    __table_args__ = (
        UniqueConstraint("rule_pack_id", "version_no", name="uq_stat_rule_pack_version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    rule_pack_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("statutory_rule_packs.id"), nullable=False
    )
    version_no: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    rules_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="draft", server_default=text("'draft'")
    )
    validated_by_ca: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )


class SalaryStructure(TenantScopedMixin, Base):
    """Formula-based earnings/deductions template scoped to a legal entity."""

    __tablename__ = "salary_structures"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_salary_structures_tenant_id"),
        UniqueConstraint(
            "tenant_id", "legal_entity_id", "name", name="uq_salary_structures_entity_name"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_salary_struct_entity",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    components_formula_jsonb: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )


class PayrollYtdImport(TenantScopedMixin, Base):
    """Mid-year YTD opening balances & Form 12B previous employer figures with Owner/Finance sign-off."""

    __tablename__ = "payroll_ytd_imports"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_ytd_imports_tenant_id"),
        UniqueConstraint("tenant_id", "employee_id", "financial_year", name="uq_ytd_emp_fy"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_ytd_employee",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "signed_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_ytd_signed_by",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    financial_year: Mapped[str] = mapped_column(String(16), nullable=False)
    is_opening_balance: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    ytd_gross: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    ytd_tds: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    ytd_epf: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    ytd_esi: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    ytd_pt: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    prev_emp_income: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    prev_emp_tds: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    months_elapsed: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    validation_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending_signoff", server_default=text("'pending_signoff'")
    )
    validation_warnings_jsonb: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    signed_by_membership_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PayrollAdhocInput(TenantScopedMixin, Base):
    """One-time monthly earnings, deductions, bonuses, or LOP reversals."""

    __tablename__ = "payroll_adhoc_inputs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_adhoc_inputs_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_adhoc_employee",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    pay_year: Mapped[int] = mapped_column(Integer, nullable=False)
    pay_month: Mapped[int] = mapped_column(Integer, nullable=False)
    component_code: Mapped[str] = mapped_column(String(48), nullable=False)
    component_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(
        String(32), nullable=False, default="earning", server_default=text("'earning'")
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    is_taxable: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    lop_reversal_days: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)


class EmployeeLoan(TenantScopedMixin, Base):
    """Employee salary loan or advance with scheduled monthly EMI deduction."""

    __tablename__ = "employee_loans"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_employee_loans_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_loans_employee",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    loan_type: Mapped[str] = mapped_column(String(64), nullable=False)
    principal_amt: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    emi_amt: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    balance_amt: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    start_year: Mapped[int] = mapped_column(Integer, nullable=False)
    start_month: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="active", server_default=text("'active'")
    )


class TaxDeclaration(TenantScopedMixin, Base):
    """ESS regime selection, Investment Declaration (ITD), and Finance POI verification."""

    __tablename__ = "tax_declarations"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_tax_declarations_tenant_id"),
        UniqueConstraint("tenant_id", "employee_id", "financial_year", name="uq_tax_decl_emp_fy"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_tax_decl_employee",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "verified_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_tax_decl_verifier",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    financial_year: Mapped[str] = mapped_column(String(16), nullable=False)
    regime: Mapped[str] = mapped_column(
        String(16), nullable=False, default="new", server_default=text("'new'")
    )
    declared_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    verified_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    proofs_s3_keys: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="draft", server_default=text("'draft'")
    )
    verified_by_membership_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PayrollRun(TenantScopedMixin, Base):
    """Monthly payroll run supporting Sandbox Dry-Run & 2-Stage Maker-Checker Lock."""

    __tablename__ = "payroll_runs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_payroll_runs_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_payroll_run_entity",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "pay_group_id"],
            ["pay_groups.tenant_id", "pay_groups.id"],
            name="fk_payroll_run_pay_group",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "computed_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_payroll_run_maker",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "approved_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_payroll_run_checker",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "finalized_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_payroll_run_finalizer",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    pay_group_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    pay_year: Mapped[int] = mapped_column(Integer, nullable=False)
    pay_month: Mapped[int] = mapped_column(Integer, nullable=False)
    is_dry_run: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="draft", server_default=text("'draft'")
    )
    total_employees: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    held_employees: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    total_gross: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    total_deductions: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    total_employer_statutory: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    total_net: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    validation_summary_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    computed_by_membership_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    approved_by_membership_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    unlock_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    finalized_by_membership_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PayrollItem(TenantScopedMixin, Base):
    """Per-employee (or mid-month segment) payroll computation & frozen payslip snapshot."""

    __tablename__ = "payroll_items"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_payroll_items_tenant_id"),
        UniqueConstraint(
            "tenant_id",
            "payroll_run_id",
            "employee_id",
            "segment_start_date",
            name="uq_payroll_item_segment",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "payroll_run_id"],
            ["payroll_runs.tenant_id", "payroll_runs.id"],
            name="fk_payroll_item_run",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_payroll_item_employee",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    payroll_run_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    segment_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    segment_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    day_calc_basis: Mapped[str] = mapped_column(
        String(32), nullable=False, default="calendar_days", server_default=text("'calendar_days'")
    )
    denominator_days: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    paid_days: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    lop_days: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    gross_pay: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    total_deductions: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    employer_statutory: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    net_pay: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    payout_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="ready", server_default=text("'ready'")
    )
    hold_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_fnf: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    payslip_snapshot_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    payslip_s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    payslip_pdf_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    payslip_password_hint: Mapped[str | None] = mapped_column(String(200), nullable=True)


class PayrollItemLine(Base):
    """Normalized accounting line for fast SQL aggregation, 24Q/Form 16 & JV reporting."""

    __tablename__ = "payroll_item_lines"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "payroll_item_id"],
            ["payroll_items.tenant_id", "payroll_items.id"],
            name="fk_payroll_line_item",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    payroll_item_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    pay_year: Mapped[int] = mapped_column(Integer, nullable=False)
    pay_month: Mapped[int] = mapped_column(Integer, nullable=False)
    component_code: Mapped[str] = mapped_column(String(48), nullable=False)
    component_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    taxable_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    is_arrear: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )


class DisbursementBatch(TenantScopedMixin, Base):
    """Bank NEFT payout batch (regular salary excluding on-hold, or off-cycle hold release)."""

    __tablename__ = "disbursement_batches"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_disbursement_batches_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_disb_batch_entity",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "payroll_run_id"],
            ["payroll_runs.tenant_id", "payroll_runs.id"],
            name="fk_disb_batch_run",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    payroll_run_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    batch_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="regular_salary", server_default=text("'regular_salary'")
    )
    bank_format: Mapped[str] = mapped_column(
        String(32), nullable=False, default="GENERIC_NEFT", server_default=text("'GENERIC_NEFT'")
    )
    total_items: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    utr_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="generated", server_default=text("'generated'")
    )
    disbursed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PayrollHold(TenantScopedMixin, Base):
    """Held net pay record released later via off-cycle disbursement batch without re-taxing."""

    __tablename__ = "payroll_holds"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_payroll_holds_tenant_id"),
        UniqueConstraint("tenant_id", "payroll_item_id", name="uq_payroll_hold_item"),
        ForeignKeyConstraint(
            ["tenant_id", "payroll_item_id"],
            ["payroll_items.tenant_id", "payroll_items.id"],
            name="fk_payroll_hold_item",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "release_batch_id"],
            ["disbursement_batches.tenant_id", "disbursement_batches.id"],
            name="fk_payroll_hold_batch",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "released_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_payroll_hold_releaser",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    payroll_item_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    held_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="held", server_default=text("'held'")
    )
    release_batch_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    released_by_membership_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PayrollReconciliationSnapshot(Base):
    """Persisted Month-over-Month variance summary for Finance Checker review (BUG-004)."""

    __tablename__ = "payroll_reconciliation_snapshots"
    __table_args__ = (
        UniqueConstraint("tenant_id", "payroll_run_id", name="uq_payroll_recon_run"),
        ForeignKeyConstraint(
            ["tenant_id", "payroll_run_id"],
            ["payroll_runs.tenant_id", "payroll_runs.id"],
            name="fk_payroll_recon_run",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "prev_run_id"],
            ["payroll_runs.tenant_id", "payroll_runs.id"],
            name="fk_payroll_recon_prev_run",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    payroll_run_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    prev_run_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    headcount_delta: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    gross_delta: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    net_delta: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    statutory_delta: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    employee_variances_jsonb: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )
