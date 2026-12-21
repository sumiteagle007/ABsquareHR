"""Sprint 5: ESS Profile Changes, Announcements, Policies, HR Queries, Exits, Notifications & Exports.

Revision ID: 20261217_0005
Revises: 20261217_0004
Create Date: 2026-12-17
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261217_0005"
down_revision: str | None = "20261217_0004"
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
    # 1. Approval-Gated ESS Profile Change Requests (BUG-004 / REQ-ESS-002)
    op.create_table(
        "employee_profile_change_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("field_group", sa.String(48), nullable=False),
        sa.Column("proposed_values_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("supporting_doc_s3_key", sa.Text(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("reviewed_by_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_emp_profile_chg_tenant_id"),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_prof_chg_employee"),
        sa.ForeignKeyConstraint(["tenant_id", "reviewed_by_membership_id"], ["tenant_memberships.tenant_id", "tenant_memberships.id"], name="fk_prof_chg_reviewer"),
    )
    _enable_force_rls("employee_profile_change_requests")

    # 2. Targeted Company Announcements (REQ-ESS-004)
    op.create_table(
        "announcements",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("target_scope_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{\"scope\":\"all\"}'::jsonb")),
        sa.Column("is_pinned", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_announcements_tenant_id"),
    )
    _enable_force_rls("announcements")

    # 3. Policies & SOPs Library + Read-Acknowledgments (REQ-ESS-004)
    op.create_table(
        "policies",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("category", sa.String(64), nullable=False, server_default=sa.text("'hr_policy'")),
        sa.Column("version_label", sa.String(32), nullable=False, server_default=sa.text("'v1.0'")),
        sa.Column("content_or_s3_key", sa.Text(), nullable=False),
        sa.Column("target_scope_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{\"scope\":\"all\"}'::jsonb")),
        sa.Column("requires_ack", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_policies_tenant_id"),
    )
    _enable_force_rls("policies")

    op.create_table(
        "policy_acknowledgments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("policy_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.UniqueConstraint("tenant_id", "policy_id", "employee_id", name="uq_policy_ack_emp"),
        sa.ForeignKeyConstraint(["tenant_id", "policy_id"], ["policies.tenant_id", "policies.id"], name="fk_pol_ack_policy"),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_pol_ack_employee"),
    )
    _enable_force_rls("policy_acknowledgments")

    # 4. Lightweight HR Query Tickets (REQ-ESS-005)
    op.create_table(
        "hr_queries",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assigned_to_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("ticket_no", sa.String(32), nullable=False),
        sa.Column("category", sa.String(48), nullable=False),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default=sa.text("'open'")),
        sa.Column("messages_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_hr_queries_tenant_id"),
        sa.UniqueConstraint("tenant_id", "ticket_no", name="uq_hr_queries_ticket_no"),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_hr_query_employee"),
        sa.ForeignKeyConstraint(["tenant_id", "assigned_to_membership_id"], ["tenant_memberships.tenant_id", "tenant_memberships.id"], name="fk_hr_query_assignee"),
    )
    _enable_force_rls("hr_queries")

    # 5. Exit Management & F&F Separation Records (REQ-EXT-001, REQ-EXT-004)
    op.create_table(
        "exit_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("separation_type", sa.String(32), nullable=False),
        sa.Column("initiated_by_role", sa.String(24), nullable=False, server_default=sa.text("'hr'")),
        sa.Column("resignation_date", sa.Date(), nullable=False),
        sa.Column("notice_period_days", sa.Integer(), nullable=False, server_default=sa.text("30")),
        sa.Column("calculated_lwd", sa.Date(), nullable=False),
        sa.Column("approved_lwd", sa.Date(), nullable=True),
        sa.Column("notice_buyout_days", sa.Numeric(6, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("notice_shortfall_days", sa.Numeric(6, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("encashable_leave_days", sa.Numeric(6, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default=sa.text("'initiated'")),
        sa.Column("fnf_payroll_item_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("fnf_summary_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("access_revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_exit_requests_tenant_id"),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], name="fk_exit_req_employee"),
        sa.ForeignKeyConstraint(["tenant_id", "fnf_payroll_item_id"], ["payroll_items.tenant_id", "payroll_items.id"], name="fk_exit_req_fnf_item"),
    )
    _enable_force_rls("exit_requests")

    # 6. Event-Driven In-App & Email Notification Log (BUG-004 / ST-706)
    op.create_table(
        "notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("recipient_membership_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("channel", sa.String(24), nullable=False, server_default=sa.text("'in_app'")),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("payload_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivery_status", sa.String(24), nullable=False, server_default=sa.text("'sent'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.ForeignKeyConstraint(["tenant_id", "recipient_membership_id"], ["tenant_memberships.tenant_id", "tenant_memberships.id"], name="fk_notif_recipient"),
    )
    op.create_index(
        "ix_notifications_unread_member",
        "notifications",
        ["tenant_id", "recipient_membership_id", "created_at"],
        unique=False,
        postgresql_where=sa.text("read_at IS NULL"),
    )
    _enable_force_rls("notifications")

    # 7. Async Export Jobs (BUG-004 / ST-705)
    op.create_table(
        "async_export_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("requested_by_membership_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("job_type", sa.String(64), nullable=False),
        sa.Column("filters_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("status", sa.String(32), nullable=False, server_default=sa.text("'queued'")),
        sa.Column("s3_key", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.ForeignKeyConstraint(["tenant_id", "requested_by_membership_id"], ["tenant_memberships.tenant_id", "tenant_memberships.id"], name="fk_export_job_requester"),
    )
    _enable_force_rls("async_export_jobs")


def downgrade() -> None:
    for tbl in (
        "async_export_jobs",
        "notifications",
        "exit_requests",
        "hr_queries",
        "policy_acknowledgments",
        "policies",
        "announcements",
        "employee_profile_change_requests",
    ):
        op.drop_table(tbl)
