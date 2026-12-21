"""Sprint 2: Organization structure, pay groups, employee master, sensitive vault, and btree_gist history.

Revision ID: 20261217_0002
Revises: 20261217_0001
Create Date: 2026-12-17
"""

from __future__ import annotations

from typing import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261217_0002"
down_revision: str | None = "20261217_0001"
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
    # 1. branches
    op.create_table(
        "branches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("legal_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("state_code", sa.String(16), nullable=False),
        sa.Column("country_code", sa.String(8), nullable=False, server_default=sa.text("'IN'")),
        sa.Column("timezone", sa.String(64), nullable=False, server_default=sa.text("'Asia/Kolkata'")),
        sa.Column("lat", sa.Numeric(9, 6), nullable=True),
        sa.Column("lng", sa.Numeric(9, 6), nullable=True),
        sa.Column("geofence_radius_m", sa.Integer(), nullable=True),
        sa.Column("allowed_ips_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_branches_tenant_id"),
        sa.ForeignKeyConstraint(["tenant_id", "legal_entity_id"], ["legal_entities.tenant_id", "legal_entities.id"], name="fk_branches_legal_entity"),
    )
    _enable_force_rls("branches")

    # 2. grades
    op.create_table(
        "grades",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("legal_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("level_order", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_grades_tenant_id"),
        sa.UniqueConstraint("tenant_id", "legal_entity_id", "code", name="uq_grades_tenant_entity_code"),
        sa.ForeignKeyConstraint(["tenant_id", "legal_entity_id"], ["legal_entities.tenant_id", "legal_entities.id"], name="fk_grades_legal_entity"),
    )
    _enable_force_rls("grades")

    # 3. cost_centers
    op.create_table(
        "cost_centers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("legal_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_cost_centers_tenant_id"),
        sa.UniqueConstraint("tenant_id", "legal_entity_id", "code", name="uq_cost_centers_tenant_entity_code"),
        sa.ForeignKeyConstraint(["tenant_id", "legal_entity_id"], ["legal_entities.tenant_id", "legal_entities.id"], name="fk_cost_centers_legal_entity"),
    )
    _enable_force_rls("cost_centers")

    # 4. departments (head_employee_id stored as UUID; employee->dept FK lives on employees)
    op.create_table(
        "departments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("legal_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("parent_dept_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("head_employee_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_departments_tenant_id"),
        sa.ForeignKeyConstraint(["tenant_id", "legal_entity_id"], ["legal_entities.tenant_id", "legal_entities.id"], name="fk_departments_legal_entity"),
        sa.ForeignKeyConstraint(["tenant_id", "parent_dept_id"], ["departments.tenant_id", "departments.id"], name="fk_departments_parent"),
    )
    _enable_force_rls("departments")

    # 5. designations
    op.create_table(
        "designations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("grade_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_designations_tenant_id"),
        sa.ForeignKeyConstraint(["tenant_id", "grade_id"], ["grades.tenant_id", "grades.id"], name="fk_designations_grade"),
    )
    _enable_force_rls("designations")

    # 6. pay_groups
    op.create_table(
        "pay_groups",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("legal_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("pay_day_of_month", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("attendance_cutoff_start_day", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("attendance_cutoff_end_day", sa.Integer(), nullable=False, server_default=sa.text("31")),
        sa.Column("day_calc_basis", sa.String(32), nullable=False, server_default=sa.text("'calendar_days'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_pay_groups_tenant_id"),
        sa.ForeignKeyConstraint(["tenant_id", "legal_entity_id"], ["legal_entities.tenant_id", "legal_entities.id"], name="fk_pay_groups_legal_entity"),
    )
    _enable_force_rls("pay_groups")

    # 7. employee_id_series
    op.create_table(
        "employee_id_series",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("legal_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("employment_type", sa.String(32), nullable=False, server_default=sa.text("'full_time'")),
        sa.Column("prefix", sa.String(20), nullable=False, server_default=sa.text("'EMP-'")),
        sa.Column("next_number", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("padding_width", sa.Integer(), nullable=False, server_default=sa.text("4")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_emp_id_series_tenant_id"),
        sa.UniqueConstraint("tenant_id", "legal_entity_id", "employment_type", name="uq_emp_id_series_type"),
        sa.ForeignKeyConstraint(["tenant_id", "legal_entity_id"], ["legal_entities.tenant_id", "legal_entities.id"], name="fk_emp_id_series_legal_entity"),
    )
    _enable_force_rls("employee_id_series")

    # 8. employees
    op.create_table(
        "employees",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("legal_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dept_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("designation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("grade_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("manager_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("dotted_manager_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("cost_center_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("pay_group_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("emp_code", sa.String(64), nullable=False),
        sa.Column("first_name", sa.String(120), nullable=False),
        sa.Column("last_name", sa.String(120), nullable=False),
        sa.Column("work_email", sa.String(320), nullable=False),
        sa.Column("phone", sa.String(32), nullable=True),
        sa.Column("dob", sa.Date(), nullable=True),
        sa.Column("gender", sa.String(32), nullable=True),
        sa.Column("employment_type", sa.String(32), nullable=False, server_default=sa.text("'full_time'")),
        sa.Column("employee_category", sa.String(64), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default=sa.text("'probation'")),
        sa.Column("doj", sa.Date(), nullable=False),
        sa.Column("probation_end_date", sa.Date(), nullable=True),
        sa.Column("contract_end_date", sa.Date(), nullable=True),
        sa.Column("custom_fields_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_employees_tenant_id"),
        sa.UniqueConstraint("tenant_id", "legal_entity_id", "emp_code", name="uq_employees_entity_emp_code"),
        sa.UniqueConstraint("tenant_id", "work_email", name="uq_employees_tenant_work_email"),
        sa.ForeignKeyConstraint(["tenant_id", "legal_entity_id"], ["legal_entities.tenant_id", "legal_entities.id"], name="fk_emp_legal_entity"),
        sa.ForeignKeyConstraint(["tenant_id", "membership_id"], ["tenant_memberships.tenant_id", "tenant_memberships.id"], name="fk_emp_membership"),
        sa.ForeignKeyConstraint(["tenant_id", "branch_id"], ["branches.tenant_id", "branches.id"], name="fk_emp_branch"),
        sa.ForeignKeyConstraint(["tenant_id", "dept_id"], ["departments.tenant_id", "departments.id"], name="fk_emp_dept"),
        sa.ForeignKeyConstraint(["tenant_id", "designation_id"], ["designations.tenant_id", "designations.id"], name="fk_emp_designation"),
        sa.ForeignKeyConstraint(["tenant_id", "grade_id"], ["grades.tenant_id", "grades.id"], name="fk_emp_grade"),
        sa.ForeignKeyConstraint(["tenant_id", "manager_id"], ["employees.tenant_id", "employees.id"], name="fk_emp_manager"),
        sa.ForeignKeyConstraint(["tenant_id", "dotted_manager_id"], ["employees.tenant_id", "employees.id"], name="fk_emp_dotted_manager"),
        sa.ForeignKeyConstraint(["tenant_id", "cost_center_id"], ["cost_centers.tenant_id", "cost_centers.id"], name="fk_emp_cost_center"),
        sa.ForeignKeyConstraint(["tenant_id", "pay_group_id"], ["pay_groups.tenant_id", "pay_groups.id"], name="fk_emp_pay_group"),
    )
    _enable_force_rls("employees")

    # 9. employee_sensitive_data
    op.create_table(
        "employee_sensitive_data",
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("pan_enc", sa.Text(), nullable=True),
        sa.Column("aadhaar_last4", sa.String(4), nullable=True),
        sa.Column("uan", sa.String(32), nullable=True),
        sa.Column("esic_no", sa.String(32), nullable=True),
        sa.Column("bank_account_enc", sa.Text(), nullable=True),
        sa.Column("bank_ifsc", sa.String(16), nullable=True),
        sa.Column("bank_name", sa.String(150), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.PrimaryKeyConstraint("tenant_id", "employee_id", name="pk_emp_sensitive_data"),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_emp_sensitive_employee"),
    )
    _enable_force_rls("employee_sensitive_data")

    # 10. employee_contacts_nominees
    op.create_table(
        "employee_contacts_nominees",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("record_type", sa.String(32), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("relation", sa.String(64), nullable=False),
        sa.Column("phone", sa.String(32), nullable=True),
        sa.Column("nomination_pct", sa.Numeric(5, 2), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_emp_contacts_employee"),
    )
    _enable_force_rls("employee_contacts_nominees")

    # 11. employee_job_history (+ PostgreSQL btree_gist EXCLUDE USING gist)
    op.create_table(
        "employee_job_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dept_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("designation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("grade_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("manager_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("pay_group_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("change_reason", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_job_hist_employee"),
        sa.ForeignKeyConstraint(["tenant_id", "branch_id"], ["branches.tenant_id", "branches.id"], name="fk_job_hist_branch"),
        sa.ForeignKeyConstraint(["tenant_id", "dept_id"], ["departments.tenant_id", "departments.id"], name="fk_job_hist_dept"),
        sa.ForeignKeyConstraint(["tenant_id", "designation_id"], ["designations.tenant_id", "designations.id"], name="fk_job_hist_designation"),
        sa.ForeignKeyConstraint(["tenant_id", "grade_id"], ["grades.tenant_id", "grades.id"], name="fk_job_hist_grade"),
        sa.ForeignKeyConstraint(["tenant_id", "manager_id"], ["employees.tenant_id", "employees.id"], name="fk_job_hist_manager"),
        sa.ForeignKeyConstraint(["tenant_id", "pay_group_id"], ["pay_groups.tenant_id", "pay_groups.id"], name="fk_job_hist_pay_group"),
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
    _enable_force_rls("employee_job_history")

    # 12. employee_comp_history (+ PostgreSQL btree_gist EXCLUDE USING gist)
    op.create_table(
        "employee_comp_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("annual_ctc", sa.Numeric(14, 2), nullable=False),
        sa.Column("monthly_gross", sa.Numeric(14, 2), nullable=False),
        sa.Column("components_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("revision_reason", sa.String(128), nullable=False),
        sa.Column("arrears_processed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_comp_hist_employee"),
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
    _enable_force_rls("employee_comp_history")

    # 13. employee_documents
    op.create_table(
        "employee_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("doc_type", sa.String(64), nullable=False),
        sa.Column("sensitivity_class", sa.String(32), nullable=False, server_default=sa.text("'general'")),
        sa.Column("file_name", sa.String(255), nullable=False),
        sa.Column("s3_key", sa.Text(), nullable=False),
        sa.Column("scan_status", sa.String(32), nullable=False, server_default=sa.text("'quarantined'")),
        sa.Column("verification_status", sa.String(32), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_emp_docs_employee"),
    )
    _enable_force_rls("employee_documents")

    # 14. dpdp_consents
    op.create_table(
        "dpdp_consents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("notice_version", sa.String(32), nullable=False),
        sa.Column("consent_scope", sa.String(64), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_dpdp_consents_employee"),
    )
    _enable_force_rls("dpdp_consents")


def downgrade() -> None:
    for tbl in (
        "dpdp_consents",
        "employee_documents",
        "employee_comp_history",
        "employee_job_history",
        "employee_contacts_nominees",
        "employee_sensitive_data",
        "employees",
        "employee_id_series",
        "pay_groups",
        "designations",
        "departments",
        "cost_centers",
        "grades",
        "branches",
    ):
        op.drop_table(tbl)
