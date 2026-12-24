"""Add asset types, unique asset serials, tenant employee codes, and break sessions.

Revision ID: 20261224_0016
Revises: 20261223_0015
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261224_0016"
down_revision: str | None = "20261223_0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "asset_types",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_asset_types_tenant_id"),
        sa.UniqueConstraint("tenant_id", "code", name="uq_asset_types_tenant_code"),
    )
    op.execute("ALTER TABLE asset_types ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE asset_types FORCE ROW LEVEL SECURITY;")
    op.execute(
        """
        CREATE POLICY tenant_isolation_policy ON asset_types
          USING (tenant_id = app.current_tenant_id())
          WITH CHECK (tenant_id = app.current_tenant_id());
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE asset_types TO absquarehr_app;")

    op.create_unique_constraint(
        "uq_employee_assets_tenant_serial",
        "employee_assets",
        ["tenant_id", "serial_no"],
    )
    op.create_unique_constraint(
        "uq_employees_tenant_emp_code",
        "employees",
        ["tenant_id", "emp_code"],
    )

    op.create_table(
        "employee_breaks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("close_reason", sa.String(32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_employee_breaks_emp",
        ),
    )
    op.execute("ALTER TABLE employee_breaks ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE employee_breaks FORCE ROW LEVEL SECURITY;")
    op.execute(
        """
        CREATE POLICY tenant_isolation_policy ON employee_breaks
          USING (tenant_id = app.current_tenant_id())
          WITH CHECK (tenant_id = app.current_tenant_id());
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE employee_breaks TO absquarehr_app;")


def downgrade() -> None:
    op.execute("REVOKE ALL ON TABLE employee_breaks FROM absquarehr_app;")
    op.drop_table("employee_breaks")
    op.drop_constraint("uq_employees_tenant_emp_code", "employees", type_="unique")
    op.drop_constraint("uq_employee_assets_tenant_serial", "employee_assets", type_="unique")
    op.execute("REVOKE ALL ON TABLE asset_types FROM absquarehr_app;")
    op.drop_table("asset_types")
