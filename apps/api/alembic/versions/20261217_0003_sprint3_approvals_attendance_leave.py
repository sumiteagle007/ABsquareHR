"""Sprint 3: Runtime approval instances, attendance, shifts, biometric keys, and leave ledger.

Revision ID: 20261217_0003
Revises: 20261217_0002
Create Date: 2026-12-17
"""

from __future__ import annotations

from typing import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261217_0003"
down_revision: str | None = "20261217_0002"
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
    # 1. Approval Workflows & Runtime Instances (BUG-006)
    # ------------------------------------------------------------------
    op.create_table(
        "approval_workflows",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("module", sa.String(48), nullable=False),
        sa.Column("workflow_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("conditions_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("steps_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("sla_escalation_hours", sa.Integer(), nullable=False, server_default=sa.text("48")),
        sa.Column("delegation_rules_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_approval_workflows_tenant_id"),
    )
    _enable_force_rls("approval_workflows")

    op.create_table(
        "approval_instances",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("workflow_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("workflow_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("entity_type", sa.String(48), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requester_membership_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("current_step", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("assigned_approver_membership_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sla_due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_approval_instances_tenant_id"),
        sa.ForeignKeyConstraint(["tenant_id", "workflow_id"], ["approval_workflows.tenant_id", "approval_workflows.id"], name="fk_app_inst_workflow"),
        sa.ForeignKeyConstraint(["tenant_id", "requester_membership_id"], ["tenant_memberships.tenant_id", "tenant_memberships.id"], name="fk_app_inst_requester"),
        sa.ForeignKeyConstraint(["tenant_id", "assigned_approver_membership_id"], ["tenant_memberships.tenant_id", "tenant_memberships.id"], name="fk_app_inst_approver"),
    )
    op.create_index(
        "uq_approval_pending_entity",
        "approval_instances",
        ["tenant_id", "entity_type", "entity_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.create_index(
        "ix_approval_inbox_pending",
        "approval_instances",
        ["tenant_id", "assigned_approver_membership_id", "status"],
        unique=False,
        postgresql_where=sa.text("status = 'pending'"),
    )
    _enable_force_rls("approval_instances")

    op.create_table(
        "approval_step_actions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("instance_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("step_no", sa.Integer(), nullable=False),
        sa.Column("approver_membership_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("delegated_to_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("decision", sa.String(32), nullable=False),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column("acted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.ForeignKeyConstraint(["tenant_id", "instance_id"], ["approval_instances.tenant_id", "approval_instances.id"], name="fk_app_action_instance"),
        sa.ForeignKeyConstraint(["tenant_id", "approver_membership_id"], ["tenant_memberships.tenant_id", "tenant_memberships.id"], name="fk_app_action_approver"),
        sa.ForeignKeyConstraint(["tenant_id", "delegated_to_membership_id"], ["tenant_memberships.tenant_id", "tenant_memberships.id"], name="fk_app_action_delegate"),
    )
    _enable_force_rls("approval_step_actions")

    # ------------------------------------------------------------------
    # 2. Attendance, Shifts & Biometric Bridge
    # ------------------------------------------------------------------
    op.create_table(
        "shifts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("is_night_shift", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("grace_mins", sa.Integer(), nullable=False, server_default=sa.text("15")),
        sa.Column("min_full_day_mins", sa.Integer(), nullable=False, server_default=sa.text("480")),
        sa.Column("min_half_day_mins", sa.Integer(), nullable=False, server_default=sa.text("240")),
        sa.Column("ot_eligible", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("ot_threshold_mins", sa.Integer(), nullable=False, server_default=sa.text("30")),
        sa.Column("ot_multiplier", sa.Numeric(4, 2), nullable=False, server_default=sa.text("1.50")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_shifts_tenant_id"),
    )
    _enable_force_rls("shifts")

    op.create_table(
        "attendance_policies",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("scope_level", sa.String(32), nullable=False),
        sa.Column("scope_ref_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("shift_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("punch_pairing_mode", sa.String(32), nullable=False, server_default=sa.text("'first_last'")),
        sa.Column("late_penalty_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("weekly_off_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{\"days\": [\"SUN\"]}'::jsonb")),
        sa.Column("ot_rules_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("max_monthly_regularizations", sa.Integer(), nullable=False, server_default=sa.text("3")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.ForeignKeyConstraint(["tenant_id", "shift_id"], ["shifts.tenant_id", "shifts.id"], name="fk_att_policy_shift"),
    )
    _enable_force_rls("attendance_policies")

    op.create_table(
        "holiday_calendars",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("holiday_date", sa.Date(), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("is_optional", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.ForeignKeyConstraint(["tenant_id", "branch_id"], ["branches.tenant_id", "branches.id"], name="fk_holiday_branch"),
    )
    _enable_force_rls("holiday_calendars")

    op.create_table(
        "biometric_api_keys",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("device_id", sa.String(100), nullable=False),
        sa.Column("key_hash", sa.Text(), nullable=False),
        sa.Column("allowed_ips_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.ForeignKeyConstraint(["tenant_id", "branch_id"], ["branches.tenant_id", "branches.id"], name="fk_bio_key_branch"),
    )
    _enable_force_rls("biometric_api_keys")

    op.create_table(
        "attendance_punches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("punch_time_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("server_received_utc", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("clock_drift_mins", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("is_offline_synced", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("verification_status", sa.String(32), nullable=False, server_default=sa.text("'verified'")),
        sa.Column("punch_type", sa.String(16), nullable=False),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("device_id", sa.String(100), nullable=True),
        sa.Column("lat", sa.Numeric(9, 6), nullable=True),
        sa.Column("lng", sa.Numeric(9, 6), nullable=True),
        sa.Column("selfie_s3_key", sa.Text(), nullable=True),
        sa.Column("is_wfh", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.UniqueConstraint("tenant_id", "employee_id", "punch_time_utc", "source", name="uq_att_punch_dedup"),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_att_punch_emp"),
    )
    _enable_force_rls("attendance_punches")

    op.create_table(
        "attendance_daily",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shift_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("worked_mins", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("late_mins", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("ot_mins", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("is_locked", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "employee_id", "work_date", name="uq_att_daily_emp_date"),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_att_daily_emp"),
        sa.ForeignKeyConstraint(["tenant_id", "shift_id"], ["shifts.tenant_id", "shifts.id"], name="fk_att_daily_shift"),
    )
    _enable_force_rls("attendance_daily")

    op.create_table(
        "attendance_regularizations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("requested_in", sa.DateTime(timezone=True), nullable=False),
        sa.Column("requested_out", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("approval_status", sa.String(32), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_att_reg_emp"),
    )
    _enable_force_rls("attendance_regularizations")

    # ------------------------------------------------------------------
    # 3. Leave Types, Append-Only Ledger, Balances & Requests
    # ------------------------------------------------------------------
    op.create_table(
        "leave_types",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("is_paid", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("annual_entitlement", sa.Numeric(6, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("accrual_mode", sa.String(32), nullable=False, server_default=sa.text("'monthly_pro_rata'")),
        sa.Column("accrual_rules_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("eligibility_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("sandwich_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("carry_forward_cap", sa.Numeric(6, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("encashable", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("requires_attachment_after_days", sa.Numeric(4, 2), nullable=True),
        sa.Column("comp_off_expiry_days", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_leave_types_tenant_id"),
        sa.UniqueConstraint("tenant_id", "code", name="uq_leave_types_tenant_code"),
    )
    _enable_force_rls("leave_types")

    op.create_table(
        "leave_ledger",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("leave_type_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("leave_year", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(160), nullable=False),
        sa.Column("entry_type", sa.String(32), nullable=False),
        sa.Column("delta_days", sa.Numeric(6, 2), nullable=False),
        sa.Column("ref_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("tenant_id", "idempotency_key", name="uq_leave_ledger_idempotency"),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_leave_ledger_emp"),
        sa.ForeignKeyConstraint(["tenant_id", "leave_type_id"], ["leave_types.tenant_id", "leave_types.id"], name="fk_leave_ledger_type"),
    )
    _enable_force_rls("leave_ledger")
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'absquarehr_app') THEN
            REVOKE UPDATE, DELETE ON leave_ledger FROM absquarehr_app;
          END IF;
        END
        $$;
        """
    )

    op.create_table(
        "leave_balances",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("leave_type_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("leave_year", sa.Integer(), nullable=False),
        sa.Column("opening", sa.Numeric(6, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("accrued", sa.Numeric(6, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("used", sa.Numeric(6, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("pending", sa.Numeric(6, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("encashed", sa.Numeric(6, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("lapsed", sa.Numeric(6, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "employee_id", "leave_type_id", "leave_year", name="uq_leave_bal_emp_type_yr"),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_leave_bal_emp"),
        sa.ForeignKeyConstraint(["tenant_id", "leave_type_id"], ["leave_types.tenant_id", "leave_types.id"], name="fk_leave_bal_type"),
    )
    _enable_force_rls("leave_balances")

    op.create_table(
        "leave_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("leave_type_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("is_half_day", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("chargeable_days", sa.Numeric(6, 2), nullable=False),
        sa.Column("sandwich_days", sa.Numeric(6, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("month_split_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("attachment_s3_key", sa.Text(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_leave_req_emp"),
        sa.ForeignKeyConstraint(["tenant_id", "leave_type_id"], ["leave_types.tenant_id", "leave_types.id"], name="fk_leave_req_type"),
    )
    _enable_force_rls("leave_requests")


def downgrade() -> None:
    for tbl in (
        "leave_requests",
        "leave_balances",
        "leave_ledger",
        "leave_types",
        "attendance_regularizations",
        "attendance_daily",
        "attendance_punches",
        "biometric_api_keys",
        "holiday_calendars",
        "attendance_policies",
        "shifts",
        "approval_step_actions",
        "approval_instances",
        "approval_workflows",
    ):
        op.drop_table(tbl)
