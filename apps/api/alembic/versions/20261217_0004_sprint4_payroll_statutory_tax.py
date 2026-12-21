"""Sprint 4: India Payroll, Effective-Dated Statutory Rules, 2-Stage Lock, Holds & Tax Portal.

Revision ID: 20261217_0004
Revises: 20261217_0003
Create Date: 2026-12-17
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261217_0004"
down_revision: str | None = "20261217_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _enable_force_rls(table_name: str) -> None:
    op.execute(f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY;")
    op.execute(f"ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY;")
    op.execute(
        f"""
        CREATE POLICY tenant_isolation_policy ON {table_name}
          USING (tenant_id = app.current_tenant_id())
          WITH CHECK (tenant_id = app.current_tenant_id());
        """
    )


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. Platform-Owned Effective-Dated Statutory Rule Packs (No Tenant RLS)
    # ------------------------------------------------------------------
    op.create_table(
        "statutory_rule_packs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("country_code", sa.String(8), nullable=False, server_default=sa.text("'IN'")),
        sa.Column("state_code", sa.String(16), nullable=True),
        sa.Column("rule_type", sa.String(32), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    )
    op.create_index(
        "ix_statutory_packs_lookup",
        "statutory_rule_packs",
        ["country_code", "rule_type", "state_code"],
        unique=False,
    )

    op.create_table(
        "statutory_rule_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "rule_pack_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("statutory_rule_packs.id"),
            nullable=False,
        ),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("rules_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("status", sa.String(32), nullable=False, server_default=sa.text("'draft'")),
        sa.Column("validated_by_ca", sa.String(200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("rule_pack_id", "version_no", name="uq_stat_rule_pack_version"),
    )
    op.execute(
        """
        ALTER TABLE statutory_rule_versions
        ADD CONSTRAINT uq_stat_rule_published_no_overlap
        EXCLUDE USING gist (
          rule_pack_id WITH =,
          daterange(effective_from, COALESCE(effective_to, '9999-12-31'::date), '[]') WITH &&
        )
        WHERE (status = 'published');
        """
    )

    # ------------------------------------------------------------------
    # 2. Salary Structures & Link to Employee Comp History (FORCE RLS)
    # ------------------------------------------------------------------
    op.create_table(
        "salary_structures",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("legal_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "components_formula_jsonb",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_salary_structures_tenant_id"),
        sa.UniqueConstraint("tenant_id", "legal_entity_id", "name", name="uq_salary_structures_entity_name"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_salary_struct_entity",
        ),
    )
    _enable_force_rls("salary_structures")

    op.add_column(
        "employee_comp_history",
        sa.Column("salary_structure_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_comp_hist_salary_structure",
        "employee_comp_history",
        "salary_structures",
        ["tenant_id", "salary_structure_id"],
        ["tenant_id", "id"],
    )

    # ------------------------------------------------------------------
    # 3. Mid-Year YTD Imports, Ad-Hoc Inputs, Loans & ESS Tax Declarations
    # ------------------------------------------------------------------
    op.create_table(
        "payroll_ytd_imports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("financial_year", sa.String(16), nullable=False),
        sa.Column("is_opening_balance", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("ytd_gross", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("ytd_tds", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("ytd_epf", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("ytd_esi", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("ytd_pt", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("prev_emp_income", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("prev_emp_tds", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("months_elapsed", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("validation_status", sa.String(32), nullable=False, server_default=sa.text("'pending_signoff'")),
        sa.Column("validation_warnings_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("signed_by_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_ytd_imports_tenant_id"),
        sa.UniqueConstraint("tenant_id", "employee_id", "financial_year", name="uq_ytd_emp_fy"),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_ytd_employee"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "signed_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_ytd_signed_by",
        ),
    )
    _enable_force_rls("payroll_ytd_imports")

    op.create_table(
        "payroll_adhoc_inputs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("pay_year", sa.Integer(), nullable=False),
        sa.Column("pay_month", sa.Integer(), nullable=False),
        sa.Column("component_code", sa.String(48), nullable=False),
        sa.Column("component_name", sa.String(120), nullable=False),
        sa.Column("category", sa.String(32), nullable=False, server_default=sa.text("'earning'")),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("is_taxable", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("lop_reversal_days", sa.Numeric(6, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_adhoc_inputs_tenant_id"),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_adhoc_employee"),
    )
    op.create_index(
        "ix_adhoc_inputs_period",
        "payroll_adhoc_inputs",
        ["tenant_id", "pay_year", "pay_month", "employee_id"],
        unique=False,
    )
    _enable_force_rls("payroll_adhoc_inputs")

    op.create_table(
        "employee_loans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("loan_type", sa.String(64), nullable=False),
        sa.Column("principal_amt", sa.Numeric(14, 2), nullable=False),
        sa.Column("emi_amt", sa.Numeric(14, 2), nullable=False),
        sa.Column("balance_amt", sa.Numeric(14, 2), nullable=False),
        sa.Column("start_year", sa.Integer(), nullable=False),
        sa.Column("start_month", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default=sa.text("'active'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_employee_loans_tenant_id"),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_loans_employee"),
    )
    _enable_force_rls("employee_loans")

    op.create_table(
        "tax_declarations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("financial_year", sa.String(16), nullable=False),
        sa.Column("regime", sa.String(16), nullable=False, server_default=sa.text("'new'")),
        sa.Column("declared_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("verified_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("proofs_s3_keys", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("verification_status", sa.String(32), nullable=False, server_default=sa.text("'draft'")),
        sa.Column("verified_by_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_tax_declarations_tenant_id"),
        sa.UniqueConstraint("tenant_id", "employee_id", "financial_year", name="uq_tax_decl_emp_fy"),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_tax_decl_employee"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "verified_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_tax_decl_verifier",
        ),
    )
    _enable_force_rls("tax_declarations")

    # ------------------------------------------------------------------
    # 4. Payroll Runs, Items, Normalized Accounting Lines, Holds & Batches
    # ------------------------------------------------------------------
    op.create_table(
        "payroll_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("legal_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("pay_group_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("pay_year", sa.Integer(), nullable=False),
        sa.Column("pay_month", sa.Integer(), nullable=False),
        sa.Column("is_dry_run", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("status", sa.String(40), nullable=False, server_default=sa.text("'draft'")),
        sa.Column("total_employees", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("held_employees", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("total_gross", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("total_deductions", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("total_employer_statutory", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("total_net", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("validation_summary_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("computed_by_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_by_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("unlock_reason", sa.Text(), nullable=True),
        sa.Column("finalized_by_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_payroll_runs_tenant_id"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_payroll_run_entity",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "pay_group_id"],
            ["pay_groups.tenant_id", "pay_groups.id"],
            name="fk_payroll_run_pay_group",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "computed_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_payroll_run_maker",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "approved_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_payroll_run_checker",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "finalized_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_payroll_run_finalizer",
        ),
    )
    op.create_index(
        "uq_payroll_runs_live_period",
        "payroll_runs",
        ["tenant_id", "legal_entity_id", "pay_group_id", "pay_year", "pay_month"],
        unique=True,
        postgresql_where=sa.text("is_dry_run = false AND deleted_at IS NULL"),
    )
    _enable_force_rls("payroll_runs")

    op.create_table(
        "payroll_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("payroll_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("segment_start_date", sa.Date(), nullable=False),
        sa.Column("segment_end_date", sa.Date(), nullable=False),
        sa.Column("day_calc_basis", sa.String(32), nullable=False, server_default=sa.text("'calendar_days'")),
        sa.Column("denominator_days", sa.Numeric(6, 2), nullable=False),
        sa.Column("paid_days", sa.Numeric(6, 2), nullable=False),
        sa.Column("lop_days", sa.Numeric(6, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("gross_pay", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("total_deductions", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("employer_statutory", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("net_pay", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("payout_status", sa.String(32), nullable=False, server_default=sa.text("'ready'")),
        sa.Column("hold_reason", sa.Text(), nullable=True),
        sa.Column("is_fnf", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("payslip_snapshot_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("payslip_s3_key", sa.Text(), nullable=True),
        sa.Column("payslip_pdf_enc", sa.Text(), nullable=True),
        sa.Column("payslip_password_hint", sa.String(200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_payroll_items_tenant_id"),
        sa.UniqueConstraint(
            "tenant_id",
            "payroll_run_id",
            "employee_id",
            "segment_start_date",
            name="uq_payroll_item_segment",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "payroll_run_id"],
            ["payroll_runs.tenant_id", "payroll_runs.id"],
            name="fk_payroll_item_run",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_payroll_item_employee",
        ),
    )
    _enable_force_rls("payroll_items")

    op.create_table(
        "payroll_item_lines",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("payroll_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("pay_year", sa.Integer(), nullable=False),
        sa.Column("pay_month", sa.Integer(), nullable=False),
        sa.Column("component_code", sa.String(48), nullable=False),
        sa.Column("component_name", sa.String(120), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("taxable_amount", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("is_arrear", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.ForeignKeyConstraint(
            ["tenant_id", "payroll_item_id"],
            ["payroll_items.tenant_id", "payroll_items.id"],
            name="fk_payroll_line_item",
        ),
    )
    op.create_index(
        "ix_payroll_item_lines_agg",
        "payroll_item_lines",
        ["tenant_id", "pay_year", "pay_month", "component_code"],
        unique=False,
    )
    _enable_force_rls("payroll_item_lines")

    op.create_table(
        "disbursement_batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("legal_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("payroll_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("batch_type", sa.String(32), nullable=False, server_default=sa.text("'regular_salary'")),
        sa.Column("bank_format", sa.String(32), nullable=False, server_default=sa.text("'GENERIC_NEFT'")),
        sa.Column("total_items", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("total_amount", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("utr_reference", sa.String(128), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default=sa.text("'generated'")),
        sa.Column("disbursed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_disbursement_batches_tenant_id"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_disb_batch_entity",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "payroll_run_id"],
            ["payroll_runs.tenant_id", "payroll_runs.id"],
            name="fk_disb_batch_run",
        ),
    )
    _enable_force_rls("disbursement_batches")

    op.create_table(
        "payroll_holds",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("payroll_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("held_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default=sa.text("'held'")),
        sa.Column("release_batch_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("released_by_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_payroll_holds_tenant_id"),
        sa.UniqueConstraint("tenant_id", "payroll_item_id", name="uq_payroll_hold_item"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "payroll_item_id"],
            ["payroll_items.tenant_id", "payroll_items.id"],
            name="fk_payroll_hold_item",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "release_batch_id"],
            ["disbursement_batches.tenant_id", "disbursement_batches.id"],
            name="fk_payroll_hold_batch",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "released_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_payroll_hold_releaser",
        ),
    )
    _enable_force_rls("payroll_holds")

    op.create_table(
        "payroll_reconciliation_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("payroll_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("prev_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("headcount_delta", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("gross_delta", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("net_delta", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("statutory_delta", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column(
            "employee_variances_jsonb",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("tenant_id", "payroll_run_id", name="uq_payroll_recon_run"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "payroll_run_id"],
            ["payroll_runs.tenant_id", "payroll_runs.id"],
            name="fk_payroll_recon_run",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "prev_run_id"],
            ["payroll_runs.tenant_id", "payroll_runs.id"],
            name="fk_payroll_recon_prev_run",
        ),
    )
    _enable_force_rls("payroll_reconciliation_snapshots")


def downgrade() -> None:
    op.drop_table("payroll_reconciliation_snapshots")
    op.drop_table("payroll_holds")
    op.drop_table("disbursement_batches")
    op.drop_table("payroll_item_lines")
    op.drop_table("payroll_items")
    op.drop_table("payroll_runs")
    op.drop_table("tax_declarations")
    op.drop_table("employee_loans")
    op.drop_table("payroll_adhoc_inputs")
    op.drop_table("payroll_ytd_imports")
    op.drop_constraint("fk_comp_hist_salary_structure", "employee_comp_history", type_="foreignkey")
    op.drop_column("employee_comp_history", "salary_structure_id")  # expand-and-contract: verified-unused
    op.drop_table("salary_structures")
    op.drop_table("statutory_rule_versions")
    op.drop_table("statutory_rule_packs")
