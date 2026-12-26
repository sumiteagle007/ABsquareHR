"""Platform service: Self-serve tenant signup, role template seeding, and Support Access."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.database import TenantContext, activate_tenant_rls
from src.core.exceptions import ConflictError, ForbiddenError, NotFoundError, UnauthorizedError
from src.core.redis import AuthVersionStore
from src.core.security import create_access_token, hash_password
from src.identity.models import Identity, Role, TenantMembership, UserRoleAssignment
from src.identity.rbac import DEFAULT_ROLE_TEMPLATES, DataScope
from src.identity.service import write_audit_log
from src.notifications.mailer import send_transactional_email
from src.org.models import LegalEntity
from src.platform.models import Subscription, SubscriptionPlan, SupportAccessGrant, Tenant
from src.platform.schemas import (
    PlanSummary,
    SupportAccessAssumeResponse,
    SupportAccessGrantCreateRequest,
    SupportAccessGrantResponse,
    TenantSignupRequest,
    TenantSignupResponse,
    TenantSignupVerifyRequest,
)

DELETED_SLUG_MARKER = "-deleted-"


def retired_workspace_slug(slug: str, tenant_id: uuid.UUID) -> str:
    """Rewrite a deleted workspace slug so the original public URL can be reused."""
    suffix = f"{DELETED_SLUG_MARKER}{tenant_id.hex}"
    return f"{slug[: 100 - len(suffix)]}{suffix}"


async def signup_tenant(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    payload: TenantSignupRequest,
    ip_address: str | None = None,
) -> TenantSignupResponse:
    """Provision an isolated tenant, default legal entity, 10 RBAC templates, and owner membership."""
    existing_slug = (
        await session.execute(select(Tenant).where(Tenant.slug == payload.company_slug))
    ).scalar_one_or_none()
    if existing_slug is not None:
        if existing_slug.deleted_at is not None or existing_slug.status == "deleted":
            existing_slug.slug = retired_workspace_slug(existing_slug.slug, existing_slug.id)
            await session.flush()
        else:
            raise ConflictError(
                "Unable to create this workspace. Check the details or sign in.",
                code="SIGNUP_UNAVAILABLE",
            )

    plan = (
        await session.execute(
            select(SubscriptionPlan).where(SubscriptionPlan.code == payload.plan_code)
        )
    ).scalar_one_or_none()
    if plan is None:
        raise NotFoundError(f"Subscription plan '{payload.plan_code}' was not found.")

    normalized_email = payload.owner_email.strip().lower()
    identity = (
        await session.execute(select(Identity).where(Identity.email == normalized_email))
    ).scalar_one_or_none()
    if identity is not None:
        raise ConflictError(
            "Unable to create this workspace. Check the details or sign in.",
            code="SIGNUP_UNAVAILABLE",
        )

    identity = Identity(
        email=normalized_email,
        full_name=payload.owner_name.strip(),
        password_hash=hash_password(payload.password),
        mfa_enabled=False,
    )
    session.add(identity)
    await session.flush()

    tenant = Tenant(
        slug=payload.company_slug,
        name=payload.company_name.strip(),
        status="trial",
        country_code="IN",
        multi_entity_enabled=False,
    )
    session.add(tenant)
    await session.flush()

    subscription = Subscription(
        tenant_id=tenant.id,
        plan_id=plan.id,
        billing_cycle="monthly",
        billed_seats=1,
        status="trialing",
        gstin=payload.gstin,
        current_period_end=datetime.now(UTC) + timedelta(days=14),
    )
    session.add(subscription)

    # Activate RLS context for tenant-scoped inserts
    await activate_tenant_rls(session, tenant_id=tenant.id)

    legal_entity = LegalEntity(
        tenant_id=tenant.id,
        name=tenant.name,
        is_default=True,
        created_by=identity.id,
        updated_by=identity.id,
    )
    session.add(legal_entity)

    membership = TenantMembership(
        tenant_id=tenant.id,
        identity_id=identity.id,
        status="active",
        auth_version=1,
        created_by=identity.id,
        updated_by=identity.id,
    )
    session.add(membership)
    await session.flush()

    # Seed all 10 default tenant RBAC role templates
    seeded_roles: dict[str, Role] = {}
    for tpl in DEFAULT_ROLE_TEMPLATES:
        role = Role(
            tenant_id=tenant.id,
            code=tpl.code,
            name=tpl.name,
            is_system_template=True,
            requires_mfa=tpl.requires_mfa,
            permissions_jsonb=list(tpl.permissions),
            sensitive_flags_jsonb=list(tpl.sensitive_flags),
            created_by=identity.id,
            updated_by=identity.id,
        )
        session.add(role)
        seeded_roles[tpl.code] = role
    await session.flush()

    # Assign Company Owner (TENANT_ALL) + Employee (SELF)
    for code, scope in (("company_owner", DataScope.TENANT_ALL), ("employee", DataScope.SELF)):
        session.add(
            UserRoleAssignment(
                tenant_id=tenant.id,
                membership_id=membership.id,
                role_id=seeded_roles[code].id,
                data_scope=scope.value,
                created_by=identity.id,
                updated_by=identity.id,
            )
        )

    await write_audit_log(
        session=session,
        tenant_id=tenant.id,
        actor_identity_id=identity.id,
        action="tenant.signup",
        entity_type="tenant",
        entity_id=tenant.id,
        after_jsonb={"plan_code": plan.code, "slug": tenant.slug},
        ip_address=ip_address,
    )

    verify_code = secrets.token_urlsafe(24)
    await auth_store.store_email_verify_hash(
        normalized_email,
        hashlib.sha256(verify_code.encode("utf-8")).hexdigest(),
    )
    verify_url = f"{settings.public_app_url.rstrip('/')}/signup"
    send_transactional_email(
        to_email=normalized_email,
        subject="Verify your ABsquareHR workspace email",
        text_body=(
            "Use this verification code to activate your ABsquareHR workspace:\n\n"
            f"{verify_code}\n\n"
            f"Open {verify_url} and enter this code. "
            "This code expires in 24 hours."
        ),
        html_body=(
            "<p>Use this verification code to activate your ABsquareHR workspace:</p>"
            f"<p><strong>{verify_code}</strong></p>"
            f"<p>Open <a href=\"{verify_url}\">{verify_url}</a> and enter this code.</p>"
            "<p>This code expires in 24 hours.</p>"
        ),
    )

    return TenantSignupResponse(
        status="verification_required",
        tenant_id=tenant.id,
        tenant_slug=tenant.slug,
        legal_entity_id=legal_entity.id,
        membership_id=membership.id,
        plan_code=plan.code,
        access_token=None,
        expires_in_seconds=settings.access_token_ttl_minutes * 60,
    )


async def verify_signup_email(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    payload: TenantSignupVerifyRequest,
) -> TenantSignupResponse:
    """Activate a newly signed-up owner after the emailed verification code is confirmed."""
    normalized_email = payload.email.strip().lower()
    expected = await auth_store.get_email_verify_hash(normalized_email)
    presented = hashlib.sha256(payload.code.strip().encode("utf-8")).hexdigest()
    if expected is None or not secrets.compare_digest(expected, presented):
        raise UnauthorizedError("Invalid or expired verification code.", code="EMAIL_VERIFY_INVALID")

    identity = (
        await session.execute(select(Identity).where(Identity.email == normalized_email))
    ).scalar_one_or_none()
    if identity is None:
        raise UnauthorizedError("Invalid or expired verification code.", code="EMAIL_VERIFY_INVALID")

    identity.email_verified_at = datetime.now(UTC)
    from src.core.database import activate_identity_rls

    await activate_identity_rls(session, identity_id=identity.id)
    membership = (
        await session.execute(
            select(TenantMembership).where(TenantMembership.identity_id == identity.id)
        )
    ).scalars().first()
    if membership is None:
        raise NotFoundError("Workspace membership was not found.")
    await activate_tenant_rls(session, tenant_id=membership.tenant_id)
    tenant = (
        await session.execute(select(Tenant).where(Tenant.id == membership.tenant_id))
    ).scalar_one()
    subscription = (
        await session.execute(select(Subscription).where(Subscription.tenant_id == tenant.id))
    ).scalar_one()
    plan = (
        await session.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == subscription.plan_id))
    ).scalar_one()
    legal_entity = (
        await session.execute(
            select(LegalEntity).where(
                LegalEntity.tenant_id == tenant.id,
                LegalEntity.is_default.is_(True),
            )
        )
    ).scalar_one()

    await auth_store.set_auth_version(tenant.id, identity.id, membership.auth_version)
    await auth_store.clear_email_verify_hash(normalized_email)
    access_token = create_access_token(
        identity_id=identity.id,
        tenant_id=tenant.id,
        membership_id=membership.id,
        auth_version=membership.auth_version,
    )
    return TenantSignupResponse(
        status="authenticated",
        tenant_id=tenant.id,
        tenant_slug=tenant.slug,
        legal_entity_id=legal_entity.id,
        membership_id=membership.id,
        plan_code=plan.code,
        access_token=access_token,
        expires_in_seconds=settings.access_token_ttl_minutes * 60,
    )


async def list_plans(session: AsyncSession) -> list[PlanSummary]:
    plans = (
        await session.execute(select(SubscriptionPlan).order_by(SubscriptionPlan.base_fee_inr))
    ).scalars().all()
    return [
        PlanSummary(
            code=p.code,
            name=p.name,
            base_fee_inr=p.base_fee_inr,
            included_seats=p.included_seats,
            pepm_inr=p.pepm_inr,
        )
        for p in plans
    ]


async def create_support_grant(
    *,
    session: AsyncSession,
    ctx: TenantContext,
    payload: SupportAccessGrantCreateRequest,
    ip_address: str | None = None,
) -> SupportAccessGrantResponse:
    grant = SupportAccessGrant(
        tenant_id=ctx.tenant_id,
        granted_by_identity_id=ctx.identity_id,
        access_level=payload.access_level,
        reason=payload.reason.strip(),
        expires_at=datetime.now(UTC) + timedelta(hours=payload.duration_hours),
    )
    session.add(grant)
    await session.flush()

    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="support_access.granted",
        entity_type="support_access_grant",
        entity_id=grant.id,
        after_jsonb={"access_level": grant.access_level, "duration_hours": payload.duration_hours},
        ip_address=ip_address,
    )
    return SupportAccessGrantResponse(
        id=grant.id,
        tenant_id=grant.tenant_id,
        access_level=grant.access_level,
        reason=grant.reason,
        expires_at=grant.expires_at,
        revoked_at=grant.revoked_at,
        created_at=grant.created_at,
    )


async def revoke_support_grant(
    *,
    session: AsyncSession,
    ctx: TenantContext,
    grant_id: uuid.UUID,
    ip_address: str | None = None,
) -> SupportAccessGrantResponse:
    grant = (
        await session.execute(
            select(SupportAccessGrant).where(
                SupportAccessGrant.id == grant_id,
                SupportAccessGrant.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if grant is None:
        raise NotFoundError("Support access grant not found.")

    grant.revoked_at = datetime.now(UTC)
    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="support_access.revoked",
        entity_type="support_access_grant",
        entity_id=grant.id,
        ip_address=ip_address,
    )
    return SupportAccessGrantResponse(
        id=grant.id,
        tenant_id=grant.tenant_id,
        access_level=grant.access_level,
        reason=grant.reason,
        expires_at=grant.expires_at,
        revoked_at=grant.revoked_at,
        created_at=grant.created_at,
    )


async def list_support_grants(
    *,
    session: AsyncSession,
    ctx: TenantContext,
) -> list[SupportAccessGrantResponse]:
    grants = (
        await session.execute(
            select(SupportAccessGrant)
            .where(SupportAccessGrant.tenant_id == ctx.tenant_id)
            .order_by(SupportAccessGrant.created_at.desc())
        )
    ).scalars().all()
    return [
        SupportAccessGrantResponse(
            id=g.id,
            tenant_id=g.tenant_id,
            access_level=g.access_level,
            reason=g.reason,
            expires_at=g.expires_at,
            revoked_at=g.revoked_at,
            created_at=g.created_at,
        )
        for g in grants
    ]


async def assume_support_grant(
    *,
    session: AsyncSession,
    actor_identity_id: uuid.UUID,
    grant_id: uuid.UUID,
    ip_address: str | None = None,
) -> SupportAccessAssumeResponse:
    """BUG-110: Exchange an active tenant-consented SupportAccessGrant for a bounded support JWT."""
    identity = (
        await session.execute(select(Identity).where(Identity.id == actor_identity_id))
    ).scalar_one_or_none()
    if identity is None or identity.status != "active" or not identity.is_platform_admin:
        raise ForbiddenError(
            "Only an active Platform Super Admin may assume a Support Access grant.",
            code="PLATFORM_ADMIN_REQUIRED",
        )
    if not identity.mfa_enabled:
        raise ForbiddenError(
            "Platform Super Admin must have MFA enabled before assuming a Support Access session.",
            code="MFA_REQUIRED_FOR_SUPPORT_ACCESS",
        )

    grant = (
        await session.execute(select(SupportAccessGrant).where(SupportAccessGrant.id == grant_id))
    ).scalar_one_or_none()
    if grant is None:
        raise NotFoundError("Support access grant not found.")

    now = datetime.now(UTC)
    if grant.revoked_at is not None or grant.expires_at <= now:
        raise ForbiddenError(
            "Support access grant is expired or revoked.",
            code="SUPPORT_ACCESS_INVALID",
        )
    if grant.super_admin_identity_id is not None and grant.super_admin_identity_id != identity.id:
        raise ForbiddenError(
            "Support access grant is bound to a different Platform Super Admin.",
            code="SUPPORT_ACCESS_BOUND_OTHER",
        )

    grant.super_admin_identity_id = identity.id
    remaining_secs = max(60, int((grant.expires_at - now).total_seconds()))
    ttl_mins = max(1, min(settings.access_token_ttl_minutes, remaining_secs // 60))

    # Activate tenant RLS (without read_only lock yet) to record immutable tenant-visible audit log
    await activate_tenant_rls(session, tenant_id=grant.tenant_id)
    await write_audit_log(
        session=session,
        tenant_id=grant.tenant_id,
        actor_identity_id=identity.id,
        action="support_access.assumed",
        entity_type="support_access_grant",
        entity_id=grant.id,
        after_jsonb={"access_level": grant.access_level, "ttl_minutes": ttl_mins},
        ip_address=ip_address,
        support_grant_id=grant.id,
    )

    support_jwt = create_access_token(
        identity_id=identity.id,
        tenant_id=grant.tenant_id,
        membership_id=identity.id,
        auth_version=1,
        support_grant_id=grant.id,
        ttl_minutes=ttl_mins,
    )
    return SupportAccessAssumeResponse(
        grant_id=grant.id,
        tenant_id=grant.tenant_id,
        access_level=grant.access_level,
        expires_at=grant.expires_at,
        access_token=support_jwt,
        expires_in_seconds=ttl_mins * 60,
    )
