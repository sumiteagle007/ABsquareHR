"""SQLAlchemy 2.0 ORM models for Version 2 Finance Sync, Webhooks, API Keys, Custom Reports & SSO."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.core.models import Base, TenantScopedMixin, uuid7


class AccountingLedgerMapping(TenantScopedMixin, Base):
    """Maps payroll component codes to Tally Prime / Zoho Books GL accounts (ST-804)."""

    __tablename__ = "accounting_ledger_mappings"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_accounting_ledger_tenant_id"),
        UniqueConstraint(
            "tenant_id", "legal_entity_id", "component_code", name="uq_accounting_ledger_comp"
        ),
        CheckConstraint("entry_side IN ('debit', 'credit')", name="ck_accounting_entry_side"),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_acct_map_entity",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    component_code: Mapped[str] = mapped_column(String(48), nullable=False)
    ledger_name: Mapped[str] = mapped_column(String(160), nullable=False)
    account_code: Mapped[str | None] = mapped_column(String(48), nullable=True)
    entry_side: Mapped[str] = mapped_column(String(16), nullable=False)


class PublicApiKey(TenantScopedMixin, Base):
    """Scoped tenant REST API key stored exclusively as SHA-256 hash (ST-804)."""

    __tablename__ = "public_api_keys"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_public_api_keys_tenant_id"),
        UniqueConstraint("key_hash", name="uq_public_api_keys_hash"),
        ForeignKeyConstraint(
            ["tenant_id", "created_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_api_key_creator",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    created_by_membership_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(24), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    scopes_jsonb: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class WebhookEndpoint(TenantScopedMixin, Base):
    """SSRF-validated HTTPS outbound webhook subscription with encrypted HMAC secret (ST-804)."""

    __tablename__ = "webhook_endpoints"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_webhook_endpoints_tenant_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    target_url: Mapped[str] = mapped_column(Text, nullable=False)
    secret_enc: Mapped[str] = mapped_column(Text, nullable=False)
    subscribed_events_jsonb: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    failure_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )


class WebhookDelivery(Base):
    """Append-only outbound webhook delivery attempt & signature audit log."""

    __tablename__ = "webhook_deliveries"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_webhook_deliveries_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "endpoint_id"],
            ["webhook_endpoints.tenant_id", "webhook_endpoints.id"],
            name="fk_webhook_deliv_endpoint",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    endpoint_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    signature_header: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="queued", server_default=text("'queued'")
    )
    response_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attempt_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )


class CustomReportDefinition(TenantScopedMixin, Base):
    """Saved custom column projection & scheduled email report definition (ST-805)."""

    __tablename__ = "custom_report_definitions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_custom_reports_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "owner_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_custom_report_owner",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    owner_membership_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    base_report_code: Mapped[str] = mapped_column(String(48), nullable=False)
    selected_columns_jsonb: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    filters_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    schedule_cadence: Mapped[str | None] = mapped_column(String(32), nullable=True)
    recipient_emails_jsonb: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MessagingChannelConfig(TenantScopedMixin, Base):
    """Tenant SMS (DLT) & WhatsApp Business provider configuration (ST-805)."""

    __tablename__ = "messaging_channel_configs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_messaging_configs_tenant_id"),
        UniqueConstraint("tenant_id", "channel", name="uq_messaging_configs_channel"),
        CheckConstraint("channel IN ('sms', 'whatsapp')", name="ck_messaging_channel_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    channel: Mapped[str] = mapped_column(String(24), nullable=False)
    provider: Mapped[str] = mapped_column(String(48), nullable=False)
    sender_id_or_phone: Mapped[str] = mapped_column(String(64), nullable=False)
    dlt_entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    api_key_enc: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )


class SsoIdentityProvider(TenantScopedMixin, Base):
    """Tenant Enterprise SSO Identity Provider (Google OIDC, Microsoft Entra OIDC, SAML 2.0)."""

    __tablename__ = "sso_identity_providers"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_sso_idp_tenant_id"),
        UniqueConstraint("tenant_id", "provider_type", name="uq_sso_idp_provider"),
        CheckConstraint(
            "provider_type IN ('oidc_google', 'oidc_entra', 'oidc_custom', 'saml2')",
            name="ck_sso_provider_type",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    provider_type: Mapped[str] = mapped_column(String(32), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    issuer_url: Mapped[str] = mapped_column(Text, nullable=False)
    authorization_endpoint: Mapped[str] = mapped_column(Text, nullable=False)
    client_id: Mapped[str] = mapped_column(String(200), nullable=False)
    client_secret_enc: Mapped[str] = mapped_column(Text, nullable=False)
    allowed_domains_jsonb: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    enforce_sso_only: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
