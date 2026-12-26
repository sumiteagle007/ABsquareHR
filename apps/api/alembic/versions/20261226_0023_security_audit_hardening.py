"""Require HR Head MFA and enforce FORCE RLS on previously global identity tables.

Revision ID: 20261226_0023
Revises: 20261225_0022
Create Date: 2026-12-26
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20261226_0023"
down_revision: str | None = "20261225_0022"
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
               SET requires_mfa = TRUE,
                   updated_at = NOW()
             WHERE tenant_id = rec.id
               AND code = 'hr_head'
               AND deleted_at IS NULL;
          END LOOP;
        END $$;
        """
    )
    op.execute("ALTER TABLE identities ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE identities FORCE ROW LEVEL SECURITY;")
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
    op.execute("ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE tenants FORCE ROW LEVEL SECURITY;")
    op.execute("DROP POLICY IF EXISTS tenants_isolation_policy ON tenants;")
    op.execute(
        """
        CREATE POLICY tenants_isolation_policy ON tenants
          USING (
            current_setting('app.identity_auth_lookup', true) = 'on'
            OR id = app.current_tenant_id()
          )
          WITH CHECK (
            current_setting('app.identity_auth_lookup', true) = 'on'
            OR id = app.current_tenant_id()
          );
        """
    )
    op.execute("ALTER TABLE subscriptions ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE subscriptions FORCE ROW LEVEL SECURITY;")
    op.execute("DROP POLICY IF EXISTS subscriptions_isolation_policy ON subscriptions;")
    op.execute(
        """
        CREATE POLICY subscriptions_isolation_policy ON subscriptions
          USING (
            current_setting('app.identity_auth_lookup', true) = 'on'
            OR tenant_id = app.current_tenant_id()
          )
          WITH CHECK (
            current_setting('app.identity_auth_lookup', true) = 'on'
            OR tenant_id = app.current_tenant_id()
          );
        """
    )
    op.execute("ALTER TABLE support_access_grants ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE support_access_grants FORCE ROW LEVEL SECURITY;")
    op.execute("DROP POLICY IF EXISTS support_access_grants_isolation_policy ON support_access_grants;")
    op.execute(
        """
        CREATE POLICY support_access_grants_isolation_policy ON support_access_grants
          USING (
            current_setting('app.identity_auth_lookup', true) = 'on'
            OR tenant_id = app.current_tenant_id()
          )
          WITH CHECK (
            current_setting('app.identity_auth_lookup', true) = 'on'
            OR tenant_id = app.current_tenant_id()
          );
        """
    )
    op.execute("ALTER TABLE subscription_plans ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE subscription_plans FORCE ROW LEVEL SECURITY;")
    op.execute("DROP POLICY IF EXISTS subscription_plans_read_policy ON subscription_plans;")
    op.execute(
        """
        CREATE POLICY subscription_plans_read_policy ON subscription_plans
          FOR SELECT
          USING (
            current_setting('app.identity_auth_lookup', true) = 'on'
            OR app.current_tenant_id() IS NOT NULL
          );
        """
    )
    op.execute("ALTER TABLE statutory_rule_packs ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE statutory_rule_packs FORCE ROW LEVEL SECURITY;")
    op.execute("DROP POLICY IF EXISTS statutory_rule_packs_read_policy ON statutory_rule_packs;")
    op.execute(
        """
        CREATE POLICY statutory_rule_packs_read_policy ON statutory_rule_packs
          FOR SELECT
          USING (
            current_setting('app.identity_auth_lookup', true) = 'on'
            OR app.current_tenant_id() IS NOT NULL
          );
        """
    )
    op.execute("ALTER TABLE statutory_rule_versions ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE statutory_rule_versions FORCE ROW LEVEL SECURITY;")
    op.execute("DROP POLICY IF EXISTS statutory_rule_versions_read_policy ON statutory_rule_versions;")
    op.execute(
        """
        CREATE POLICY statutory_rule_versions_read_policy ON statutory_rule_versions
          FOR SELECT
          USING (
            current_setting('app.identity_auth_lookup', true) = 'on'
            OR app.current_tenant_id() IS NOT NULL
          );
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS statutory_rule_versions_read_policy ON statutory_rule_versions;")
    op.execute("ALTER TABLE statutory_rule_versions NO FORCE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE statutory_rule_versions DISABLE ROW LEVEL SECURITY;")
    op.execute("DROP POLICY IF EXISTS statutory_rule_packs_read_policy ON statutory_rule_packs;")
    op.execute("ALTER TABLE statutory_rule_packs NO FORCE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE statutory_rule_packs DISABLE ROW LEVEL SECURITY;")
    op.execute("DROP POLICY IF EXISTS subscription_plans_read_policy ON subscription_plans;")
    op.execute("ALTER TABLE subscription_plans NO FORCE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE subscription_plans DISABLE ROW LEVEL SECURITY;")
    op.execute("DROP POLICY IF EXISTS support_access_grants_isolation_policy ON support_access_grants;")
    op.execute("ALTER TABLE support_access_grants NO FORCE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE support_access_grants DISABLE ROW LEVEL SECURITY;")
    op.execute("DROP POLICY IF EXISTS subscriptions_isolation_policy ON subscriptions;")
    op.execute("ALTER TABLE subscriptions NO FORCE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE subscriptions DISABLE ROW LEVEL SECURITY;")
    op.execute("DROP POLICY IF EXISTS tenants_isolation_policy ON tenants;")
    op.execute("ALTER TABLE tenants NO FORCE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE tenants DISABLE ROW LEVEL SECURITY;")
    op.execute("DROP POLICY IF EXISTS identities_isolation_policy ON identities;")
    op.execute("ALTER TABLE identities NO FORCE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE identities DISABLE ROW LEVEL SECURITY;")
    op.execute(
        """
        DO $$
        DECLARE
          rec RECORD;
        BEGIN
          FOR rec IN SELECT id FROM tenants LOOP
            PERFORM set_config('app.current_tenant_id', rec.id::text, true);
            UPDATE roles
               SET requires_mfa = FALSE,
                   updated_at = NOW()
             WHERE tenant_id = rec.id
               AND code = 'hr_head'
               AND deleted_at IS NULL;
          END LOOP;
        END $$;
        """
    )
