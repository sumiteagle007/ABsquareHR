"""Remove employee-create access from Department Head.

Revision ID: 20261225_0021
Revises: 20261225_0020
Create Date: 2026-12-25
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20261225_0021"
down_revision: str | None = "20261225_0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        DO $$
        DECLARE
          rec RECORD;
        BEGIN
          FOR rec IN SELECT id FROM tenants LOOP
            PERFORM set_config('app.current_tenant_id', rec.id::text, true);
            UPDATE roles
               SET permissions_jsonb = '["billing.view", "billing.edit", "billing.export", "support_access.view", "support_access.create", "support_access.edit", "support_access.delete", "statutory.view", "org.view", "org.create", "org.edit", "org.delete", "roles.view", "roles.create", "roles.edit", "roles.delete", "workflows.view", "workflows.create", "workflows.edit", "workflows.delete", "emp.view", "emp.edit", "emp.export", "emp.delete", "attendance.view", "attendance.create", "attendance.edit", "attendance.export", "leave.view", "leave.create", "leave.edit", "leave.export", "expense.view", "expense.create", "expense.edit", "exit.view", "exit.edit", "exit.export", "recruitment.view", "recruitment.create", "recruitment.edit", "recruitment.export", "performance.view", "performance.cycle.manage", "ai.copilot.use", "ai.analytics.query", "ai.draft.confirm", "integrations.manage", "reports.view", "reports.export", "reports.custom.manage", "audit.view", "audit.export", "production.view", "production.create", "production.edit", "production.approve", "production.assign", "production.catalog", "production.catalog.global", "production.audit", "production.export"]'::jsonb,
                   updated_at = NOW()
             WHERE tenant_id = rec.id
               AND code = 'dept_head'
               AND deleted_at IS NULL;
          END LOOP;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$
        DECLARE
          rec RECORD;
        BEGIN
          FOR rec IN SELECT id FROM tenants LOOP
            PERFORM set_config('app.current_tenant_id', rec.id::text, true);
            UPDATE roles
               SET permissions_jsonb = '["billing.view", "billing.edit", "billing.export", "support_access.view", "support_access.create", "support_access.edit", "support_access.delete", "statutory.view", "org.view", "org.create", "org.edit", "org.delete", "roles.view", "roles.create", "roles.edit", "roles.delete", "workflows.view", "workflows.create", "workflows.edit", "workflows.delete", "emp.view", "emp.create", "emp.edit", "emp.export", "emp.delete", "attendance.view", "attendance.create", "attendance.edit", "attendance.export", "leave.view", "leave.create", "leave.edit", "leave.export", "expense.view", "expense.create", "expense.edit", "exit.view", "exit.edit", "exit.export", "recruitment.view", "recruitment.create", "recruitment.edit", "recruitment.export", "performance.view", "performance.cycle.manage", "ai.copilot.use", "ai.analytics.query", "ai.draft.confirm", "integrations.manage", "reports.view", "reports.export", "reports.custom.manage", "audit.view", "audit.export", "production.view", "production.create", "production.edit", "production.approve", "production.assign", "production.catalog", "production.catalog.global", "production.audit", "production.export"]'::jsonb,
                   updated_at = NOW()
             WHERE tenant_id = rec.id
               AND code = 'dept_head'
               AND deleted_at IS NULL;
          END LOOP;
        END
        $$;
        """
    )
