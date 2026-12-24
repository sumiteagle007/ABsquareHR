"""Add PHI-free RCM production catalogs, daily sheets, and leave sessions.

Revision ID: 20261224_0018
Revises: 20261224_0017
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261224_0018"
down_revision: str | None = "20261224_0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_AUDIT_COLS = [
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
    sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
]

_ROLE_PERMS: dict[str, list[str]] = {
    "employee": ["production.view", "production.create"],
    "team_leader": [
        "production.view",
        "production.create",
        "production.edit",
        "production.approve",
        "production.assign",
        "production.catalog",
        "production.audit",
    ],
    "reporting_manager": [
        "production.view",
        "production.create",
        "production.edit",
        "production.approve",
        "production.assign",
        "production.catalog",
        "production.catalog.global",
        "production.audit",
        "production.export",
    ],
    "dept_head": ["production.view", "production.approve", "production.export"],
    "hr_executive": ["production.view", "production.export"],
    "hr_head": [
        "production.view",
        "production.create",
        "production.edit",
        "production.approve",
        "production.assign",
        "production.catalog",
        "production.catalog.global",
        "production.audit",
        "production.export",
    ],
    "company_admin": [
        "production.view",
        "production.create",
        "production.edit",
        "production.approve",
        "production.assign",
        "production.catalog",
        "production.catalog.global",
        "production.audit",
        "production.export",
    ],
    "company_owner": [
        "production.view",
        "production.create",
        "production.edit",
        "production.approve",
        "production.assign",
        "production.catalog",
        "production.catalog.global",
        "production.audit",
        "production.export",
    ],
}


def _enable_rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")
    op.execute(
        f"""
        CREATE POLICY tenant_isolation_policy ON {table}
          USING (tenant_id = app.current_tenant_id())
          WITH CHECK (tenant_id = app.current_tenant_id());
        """
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE {table} TO absquarehr_app;")


def upgrade() -> None:
    op.add_column(
        "shifts",
        sa.Column("standard_break_mins", sa.Integer(), nullable=False, server_default=sa.text("60")),
    )
    op.add_column(
        "leave_requests",
        sa.Column("start_session", sa.String(16), nullable=False, server_default=sa.text("'FULL'")),
    )
    op.add_column(
        "leave_requests",
        sa.Column("end_session", sa.String(16), nullable=False, server_default=sa.text("'FULL'")),
    )
    op.execute(
        """
        UPDATE leave_requests
           SET start_session = 'FIRST_HALF', end_session = 'FIRST_HALF'
         WHERE is_half_day IS TRUE
        """
    )
    op.create_check_constraint(
        "ck_leave_start_session",
        "leave_requests",
        "start_session IN ('FULL', 'FIRST_HALF', 'SECOND_HALF')",
    )
    op.create_check_constraint(
        "ck_leave_end_session",
        "leave_requests",
        "end_session IN ('FULL', 'FIRST_HALF', 'SECOND_HALF')",
    )

    op.create_table(
        "rcm_clients",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("normalized_name", sa.String(200), nullable=False),
        sa.Column("specialty", sa.String(120), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        *_AUDIT_COLS,
        sa.UniqueConstraint("tenant_id", "id", name="uq_rcm_clients_tenant_id"),
        sa.UniqueConstraint("tenant_id", "normalized_name", name="uq_rcm_clients_tenant_name"),
    )
    op.create_table(
        "sow_master",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("rcm_phase", sa.String(32), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("normalized_name", sa.String(200), nullable=False),
        sa.Column("uom", sa.String(32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        *_AUDIT_COLS,
        sa.UniqueConstraint("tenant_id", "id", name="uq_sow_master_tenant_id"),
        sa.UniqueConstraint("tenant_id", "normalized_name", name="uq_sow_master_tenant_name"),
    )
    op.create_table(
        "sow_targets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("sow_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rcm_client_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("hourly_target", sa.Numeric(10, 2), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date(), nullable=True),
        *_AUDIT_COLS,
        sa.UniqueConstraint("tenant_id", "id", name="uq_sow_targets_tenant_id"),
        sa.ForeignKeyConstraint(["tenant_id", "sow_id"], ["sow_master.tenant_id", "sow_master.id"], name="fk_sow_target_sow"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "rcm_client_id"],
            ["rcm_clients.tenant_id", "rcm_clients.id"],
            name="fk_sow_target_client",
        ),
        sa.CheckConstraint("hourly_target > 0", name="ck_sow_target_hourly_positive"),
    )
    op.create_table(
        "employee_sow_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sow_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rcm_client_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date(), nullable=True),
        *_AUDIT_COLS,
        sa.UniqueConstraint("tenant_id", "id", name="uq_emp_sow_assign_tenant_id"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_emp_sow_assign_emp"
        ),
        sa.ForeignKeyConstraint(["tenant_id", "sow_id"], ["sow_master.tenant_id", "sow_master.id"], name="fk_emp_sow_assign_sow"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "rcm_client_id"],
            ["rcm_clients.tenant_id", "rcm_clients.id"],
            name="fk_emp_sow_assign_client",
        ),
    )
    op.create_table(
        "daily_production_sheets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("shift_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("worked_mins", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("break_mins", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("training_mins", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("downtime_mins", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("net_productive_mins", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("total_earned_mins", sa.Numeric(10, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("expected_net_mins", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("raw_efficiency_pct", sa.Numeric(8, 2), nullable=True),
        sa.Column("adjusted_efficiency_pct", sa.Numeric(8, 2), nullable=True),
        sa.Column("utilization_pct", sa.Numeric(8, 2), nullable=True),
        sa.Column("is_provisional", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("unassigned_shift", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default=sa.text("'DRAFT'")),
        sa.Column("approved_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_payroll_locked", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("day_tag", sa.String(32), nullable=False, server_default=sa.text("'NONE'")),
        *_AUDIT_COLS,
        sa.UniqueConstraint("tenant_id", "id", name="uq_daily_prod_sheet_tenant_id"),
        sa.UniqueConstraint("tenant_id", "employee_id", "work_date", name="uq_daily_prod_sheet_emp_date"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_daily_prod_sheet_emp"
        ),
        sa.ForeignKeyConstraint(["tenant_id", "shift_id"], ["shifts.tenant_id", "shifts.id"], name="fk_daily_prod_sheet_shift"),
    )
    op.create_table(
        "daily_production_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("sheet_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sow_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rcm_client_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("target_snapshot", sa.Numeric(10, 2), nullable=False),
        sa.Column("submitted_qty", sa.Numeric(12, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("rejected_qty", sa.Numeric(12, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("approved_qty", sa.Numeric(12, 2), nullable=True),
        sa.Column("earned_mins", sa.Numeric(10, 2), nullable=False, server_default=sa.text("0")),
        *_AUDIT_COLS,
        sa.UniqueConstraint("tenant_id", "id", name="uq_daily_prod_item_tenant_id"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "sheet_id"],
            ["daily_production_sheets.tenant_id", "daily_production_sheets.id"],
            name="fk_daily_prod_item_sheet",
        ),
        sa.ForeignKeyConstraint(["tenant_id", "sow_id"], ["sow_master.tenant_id", "sow_master.id"], name="fk_daily_prod_item_sow"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "rcm_client_id"],
            ["rcm_clients.tenant_id", "rcm_clients.id"],
            name="fk_daily_prod_item_client",
        ),
    )
    op.create_table(
        "daily_aux_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("sheet_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("aux_type", sa.String(16), nullable=False),
        sa.Column("reason_code", sa.String(32), nullable=False),
        sa.Column("minutes", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ticket_ref", sa.String(80), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default=sa.text("'PENDING'")),
        *_AUDIT_COLS,
        sa.UniqueConstraint("tenant_id", "id", name="uq_daily_aux_log_tenant_id"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "sheet_id"],
            ["daily_production_sheets.tenant_id", "daily_production_sheets.id"],
            name="fk_daily_aux_log_sheet",
        ),
        sa.CheckConstraint("minutes > 0", name="ck_daily_aux_minutes_positive"),
    )
    op.create_table(
        "sow_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("entity_type", sa.String(16), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("old_value", postgresql.JSONB(), nullable=True),
        sa.Column("new_value", postgresql.JSONB(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_sow_audit_logs_tenant_id"),
    )

    for table in (
        "rcm_clients",
        "sow_master",
        "sow_targets",
        "employee_sow_assignments",
        "daily_production_sheets",
        "daily_production_items",
        "daily_aux_logs",
        "sow_audit_logs",
    ):
        _enable_rls(table)
    op.execute("REVOKE UPDATE, DELETE ON sow_audit_logs FROM absquarehr_app;")

    op.create_index("ix_sow_targets_lookup", "sow_targets", ["tenant_id", "sow_id", "rcm_client_id", "effective_from"])
    op.create_index("ix_emp_sow_assign_emp", "employee_sow_assignments", ["tenant_id", "employee_id", "effective_from"])
    op.create_index("ix_daily_prod_sheet_date", "daily_production_sheets", ["tenant_id", "work_date", "status"])
    op.create_index("ix_daily_prod_item_sheet", "daily_production_items", ["tenant_id", "sheet_id"])
    op.create_index("ix_daily_aux_sheet", "daily_aux_logs", ["tenant_id", "sheet_id"])

    for code, perms in _ROLE_PERMS.items():
        perm_json = "[" + ", ".join(f'"{p}"' for p in perms) + "]"
        op.execute(
            f"""
            UPDATE roles
               SET permissions_jsonb = (
                 SELECT COALESCE(jsonb_agg(DISTINCT value), '[]'::jsonb)
                   FROM jsonb_array_elements_text(
                     COALESCE(permissions_jsonb, '[]'::jsonb) || '{perm_json}'::jsonb
                   ) AS value
               )
             WHERE code = '{code}' AND deleted_at IS NULL
            """
        )


def downgrade() -> None:
    for table in (
        "sow_audit_logs",
        "daily_aux_logs",
        "daily_production_items",
        "daily_production_sheets",
        "employee_sow_assignments",
        "sow_targets",
        "sow_master",
        "rcm_clients",
    ):
        op.execute(f"REVOKE ALL ON TABLE {table} FROM absquarehr_app;")
        op.drop_table(table)
    op.drop_column("leave_requests", "end_session")  # expand-and-contract: verified-unused
    op.drop_column("leave_requests", "start_session")  # expand-and-contract: verified-unused
    op.drop_column("shifts", "standard_break_mins")  # expand-and-contract: verified-unused
