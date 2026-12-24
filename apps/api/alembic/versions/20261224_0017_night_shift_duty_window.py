"""Add duty-window punch attribution, shift windows, and employee shift assignments.

Revision ID: 20261224_0017
Revises: 20261224_0016
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261224_0017"
down_revision: str | None = "20261224_0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "shifts",
        sa.Column("early_in_mins", sa.Integer(), nullable=False, server_default=sa.text("120")),
    )
    op.add_column(
        "shifts",
        sa.Column("late_out_mins", sa.Integer(), nullable=False, server_default=sa.text("240")),
    )
    op.add_column(
        "shifts",
        sa.Column("punch_debounce_mins", sa.Integer(), nullable=False, server_default=sa.text("2")),
    )
    op.add_column(
        "attendance_policies",
        sa.Column(
            "web_strict_punch_window",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column("attendance_punches", sa.Column("work_date", sa.Date(), nullable=True))
    op.add_column(
        "attendance_punches",
        sa.Column("shift_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "attendance_punches",
        sa.Column("outside_window", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "attendance_punches",
        sa.Column("unassigned_shift", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_foreign_key(
        "fk_att_punch_shift",
        "attendance_punches",
        "shifts",
        ["tenant_id", "shift_id"],
        ["tenant_id", "id"],
    )
    with op.get_context().autocommit_block():
        op.create_index(
            "ix_att_punch_emp_work_date",
            "attendance_punches",
            ["tenant_id", "employee_id", "work_date"],
            postgresql_concurrently=True,
        )

    op.create_table(
        "employee_shift_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shift_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_emp_shift_assign_tenant_id"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_emp_shift_assign_emp",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "shift_id"],
            ["shifts.tenant_id", "shifts.id"],
            name="fk_emp_shift_assign_shift",
        ),
    )
    op.execute("ALTER TABLE employee_shift_assignments ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE employee_shift_assignments FORCE ROW LEVEL SECURITY;")
    op.execute(
        """
        CREATE POLICY tenant_isolation_policy ON employee_shift_assignments
          USING (tenant_id = app.current_tenant_id())
          WITH CHECK (tenant_id = app.current_tenant_id());
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE employee_shift_assignments TO absquarehr_app;")
    op.create_index(
        "ix_emp_shift_assign_emp_from",
        "employee_shift_assignments",
        ["tenant_id", "employee_id", "effective_from"],
    )


def downgrade() -> None:
    op.execute("REVOKE ALL ON TABLE employee_shift_assignments FROM absquarehr_app;")
    op.drop_table("employee_shift_assignments")
    with op.get_context().autocommit_block():
        op.drop_index(
            "ix_att_punch_emp_work_date",
            table_name="attendance_punches",
            postgresql_concurrently=True,
        )
    op.drop_constraint("fk_att_punch_shift", "attendance_punches", type_="foreignkey")
    op.drop_column("attendance_punches", "unassigned_shift")  # expand-and-contract: verified-unused
    op.drop_column("attendance_punches", "outside_window")  # expand-and-contract: verified-unused
    op.drop_column("attendance_punches", "shift_id")  # expand-and-contract: verified-unused
    op.drop_column("attendance_punches", "work_date")  # expand-and-contract: verified-unused
    op.drop_column("attendance_policies", "web_strict_punch_window")  # expand-and-contract: verified-unused
    op.drop_column("shifts", "punch_debounce_mins")  # expand-and-contract: verified-unused
    op.drop_column("shifts", "late_out_mins")  # expand-and-contract: verified-unused
    op.drop_column("shifts", "early_in_mins")  # expand-and-contract: verified-unused
