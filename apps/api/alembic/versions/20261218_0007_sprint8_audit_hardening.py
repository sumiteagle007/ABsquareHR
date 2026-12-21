"""Sprint 8 CTO Audit Hardening: LegalEntity reg columns, partial GiST soft-delete & deferred dept FK.

Revision ID: 20261218_0007
Revises: 20261217_0006
Create Date: 2026-12-18
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261218_0007"
down_revision: str | None = "20261217_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Additive nullable statutory registration & branding columns on legal_entities (BUG-111)
    op.add_column("legal_entities", sa.Column("pt_reg_no", sa.String(50), nullable=True))
    op.add_column("legal_entities", sa.Column("lwf_reg_no", sa.String(50), nullable=True))
    op.add_column("legal_entities", sa.Column("logo_s3_key", sa.Text(), nullable=True))

    # 2. Deferred composite (tenant_id, head_employee_id) FK on departments (BUG-111)
    op.create_foreign_key(
        "fk_departments_head_emp",
        "departments",
        "employees",
        ["tenant_id", "head_employee_id"],
        ["tenant_id", "id"],
    )

    # 3. Date-range CHECK + soft-delete-aware partial EXCLUDE USING gist on employee_job_history (BUG-111)
    op.create_check_constraint(
        "ck_emp_job_history_valid_range",
        "employee_job_history",
        "effective_to IS NULL OR effective_to >= effective_from",
    )
    op.execute(
        "ALTER TABLE employee_job_history DROP CONSTRAINT IF EXISTS uq_emp_job_history_no_overlap;"
    )
    op.execute(
        """
        ALTER TABLE employee_job_history
        ADD CONSTRAINT uq_emp_job_history_no_overlap
        EXCLUDE USING gist (
          tenant_id WITH =,
          employee_id WITH =,
          daterange(effective_from, COALESCE(effective_to, '9999-12-31'::date), '[]') WITH &&
        )
        WHERE (deleted_at IS NULL);
        """
    )

    # 4. Date-range CHECK + soft-delete-aware partial EXCLUDE USING gist on employee_comp_history (BUG-111)
    op.create_check_constraint(
        "ck_emp_comp_history_valid_range",
        "employee_comp_history",
        "effective_to IS NULL OR effective_to >= effective_from",
    )
    op.execute(
        "ALTER TABLE employee_comp_history DROP CONSTRAINT IF EXISTS uq_emp_comp_history_no_overlap;"
    )
    op.execute(
        """
        ALTER TABLE employee_comp_history
        ADD CONSTRAINT uq_emp_comp_history_no_overlap
        EXCLUDE USING gist (
          tenant_id WITH =,
          employee_id WITH =,
          daterange(effective_from, COALESCE(effective_to, '9999-12-31'::date), '[]') WITH &&
        )
        WHERE (deleted_at IS NULL);
        """
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE employee_comp_history DROP CONSTRAINT IF EXISTS uq_emp_comp_history_no_overlap;"
    )
    op.execute(
        """
        ALTER TABLE employee_comp_history
        ADD CONSTRAINT uq_emp_comp_history_no_overlap
        EXCLUDE USING gist (
          tenant_id WITH =,
          employee_id WITH =,
          daterange(effective_from, COALESCE(effective_to, '9999-12-31'::date), '[]') WITH &&
        );
        """
    )
    op.drop_constraint("ck_emp_comp_history_valid_range", "employee_comp_history", type_="check")

    op.execute(
        "ALTER TABLE employee_job_history DROP CONSTRAINT IF EXISTS uq_emp_job_history_no_overlap;"
    )
    op.execute(
        """
        ALTER TABLE employee_job_history
        ADD CONSTRAINT uq_emp_job_history_no_overlap
        EXCLUDE USING gist (
          tenant_id WITH =,
          employee_id WITH =,
          daterange(effective_from, COALESCE(effective_to, '9999-12-31'::date), '[]') WITH &&
        );
        """
    )
    op.drop_constraint("ck_emp_job_history_valid_range", "employee_job_history", type_="check")

    op.drop_constraint("fk_departments_head_emp", "departments", type_="foreignkey")
    op.drop_column("legal_entities", "logo_s3_key")  # expand-and-contract: verified-unused
    op.drop_column("legal_entities", "lwf_reg_no")  # expand-and-contract: verified-unused
    op.drop_column("legal_entities", "pt_reg_no")  # expand-and-contract: verified-unused
