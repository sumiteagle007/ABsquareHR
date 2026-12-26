"""Tighten identity RLS, add email verification, and expose a definer email lookup.

Revision ID: 20261226_0024
Revises: 20261226_0023
Create Date: 2026-12-26
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20261226_0024"
down_revision: str | None = "20261226_0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE identities ADD COLUMN IF NOT EXISTS email_verified_at TIMESTAMPTZ;")
    op.execute(
        """
        UPDATE identities
           SET email_verified_at = COALESCE(email_verified_at, created_at, NOW())
         WHERE email_verified_at IS NULL;
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.find_identity_id_by_email(p_email text)
        RETURNS uuid
        LANGUAGE sql
        SECURITY DEFINER
        SET search_path = public
        AS $$
          SELECT id
            FROM identities
           WHERE lower(email) = lower(p_email)
             AND deleted_at IS NULL
           LIMIT 1;
        $$;
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'absquarehr_app') THEN
            GRANT EXECUTE ON FUNCTION app.find_identity_id_by_email(text) TO absquarehr_app;
          END IF;
        END
        $$;
        """
    )
    op.execute(
        """
        DO $$
        DECLARE
          rec RECORD;
        BEGIN
          FOR rec IN SELECT id FROM tenants LOOP
            PERFORM set_config('app.current_tenant_id', rec.id::text, true);
            INSERT INTO exit_clearances (
              id, tenant_id, exit_request_id, department, status, recovery_amount,
              created_at, updated_at, created_by, updated_by, version
            )
            SELECT gen_random_uuid(), req.tenant_id, req.id, dept.department, 'pending', 0,
                   NOW(), NOW(), req.created_by, req.updated_by, 1
              FROM exit_requests AS req
              CROSS JOIN (VALUES ('Manager'), ('IT'), ('Finance'), ('HR')) AS dept(department)
             WHERE req.tenant_id = rec.id
               AND req.deleted_at IS NULL
               AND NOT EXISTS (
                 SELECT 1
                   FROM exit_clearances AS clr
                  WHERE clr.tenant_id = req.tenant_id
                    AND clr.exit_request_id = req.id
                    AND clr.department = dept.department
                    AND clr.deleted_at IS NULL
               );
          END LOOP;
        END $$;
        """
    )
    op.execute("DROP POLICY IF EXISTS identities_isolation_policy ON identities;")
    op.execute(
        """
        CREATE POLICY identities_isolation_policy ON identities
          USING (
            current_setting('app.identity_auth_lookup', true) = 'on'
            OR id = app.current_identity_id()
            OR id = NULLIF(current_setting('app.identity_link_id', true), '')::uuid
            OR (
              app.current_tenant_id() IS NOT NULL
              AND (
                EXISTS (
                  SELECT 1
                    FROM tenant_memberships AS membership
                   WHERE membership.identity_id = identities.id
                     AND membership.tenant_id = app.current_tenant_id()
                     AND membership.deleted_at IS NULL
                )
                OR NOT EXISTS (
                  SELECT 1
                    FROM tenant_memberships AS membership
                   WHERE membership.identity_id = identities.id
                     AND membership.deleted_at IS NULL
                )
              )
            )
          )
          WITH CHECK (
            current_setting('app.identity_auth_lookup', true) = 'on'
            OR id = app.current_identity_id()
            OR app.current_tenant_id() IS NOT NULL
          );
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS identities_isolation_policy ON identities;")
    op.execute(
        """
        CREATE POLICY identities_isolation_policy ON identities
          USING (
            current_setting('app.identity_auth_lookup', true) = 'on'
            OR id = app.current_identity_id()
            OR app.current_tenant_id() IS NOT NULL
          )
          WITH CHECK (
            current_setting('app.identity_auth_lookup', true) = 'on'
            OR id = app.current_identity_id()
            OR app.current_tenant_id() IS NOT NULL
          );
        """
    )
    op.execute("DROP FUNCTION IF EXISTS app.find_identity_id_by_email(text);")
    op.execute("ALTER TABLE identities DROP COLUMN IF EXISTS email_verified_at;")  # expand-and-contract: verified-unused
