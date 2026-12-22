"""Backfill full SME execution & role-delegation permissions on company_owner template (QA-BUG-002).

Revision ID: 20261222_0013
Revises: 20261221_0012
Create Date: 2026-12-22
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20261222_0013"
down_revision: str | None = "20261221_0012"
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
            SET permissions_jsonb = (
              SELECT jsonb_agg(DISTINCT elem ORDER BY elem)
              FROM (
                SELECT jsonb_array_elements_text(roles.permissions_jsonb) AS elem
                UNION
                SELECT unnest(ARRAY[
                  'attendance.create',
                  'leave.create',
                  'leave.delete',
                  'payroll.run.create',
                  'payroll.run.edit',
                  'payroll.payslip.self',
                  'tax.self.view',
                  'tax.self.create',
                  'tax.self.edit',
                  'expense.create',
                  'expense.edit',
                  'exit.edit',
                  'exit.self.resign',
                  'recruitment.delete',
                  'recruitment.feedback',
                  'recruitment.referral',
                  'performance.cycle.manage',
                  'performance.edit',
                  'performance.feedback',
                  'performance.self'
                ]) AS elem
              ) merged
            )
            WHERE tenant_id = rec.id
              AND code = 'company_owner'
              AND is_system_template = true;
          END LOOP;
        END
        $$;
        """
    )


def downgrade() -> None:
    # Expand-and-Contract safe no-op downgrade so active SME owners retain payroll/cycle permissions.
    pass
