"""PostgreSQL FORCE RLS self-identity workspace discovery policy on tenant_memberships.

Revision ID: 20261221_0012
Revises: 20261221_0011
Create Date: 2026-12-21
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20261221_0012"
down_revision: str | None = "20261221_0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.current_identity_id() RETURNS uuid
        LANGUAGE sql STABLE AS $$
          SELECT NULLIF(current_setting('app.current_identity_id', true), '')::uuid;
        $$;
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'absquarehr_app') THEN
            GRANT EXECUTE ON FUNCTION app.current_identity_id() TO absquarehr_app;
          END IF;
        END
        $$;
        """
    )
    op.execute("DROP POLICY IF EXISTS tenant_isolation_policy ON tenant_memberships;")
    op.execute(
        """
        CREATE POLICY tenant_isolation_policy ON tenant_memberships
          USING (
            tenant_id = app.current_tenant_id()
            OR identity_id = app.current_identity_id()
          )
          WITH CHECK (tenant_id = app.current_tenant_id());
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS tenant_isolation_policy ON tenant_memberships;")
    op.execute(
        """
        CREATE POLICY tenant_isolation_policy ON tenant_memberships
          USING (tenant_id = app.current_tenant_id())
          WITH CHECK (tenant_id = app.current_tenant_id());
        """
    )
    op.execute("DROP FUNCTION IF EXISTS app.current_identity_id();")
