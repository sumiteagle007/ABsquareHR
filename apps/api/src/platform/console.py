"""Founder-only platform console: bootstrap, login, and workspace lifecycle."""

from __future__ import annotations

import asyncio
import hashlib
import html
import logging
import secrets
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.database import activate_identity_rls, activate_tenant_rls
from src.core.exceptions import ForbiddenError, NotFoundError, RateLimitError, UnauthorizedError
from src.core.redis import AuthVersionStore
from src.core.security import (
    create_access_token,
    create_platform_access_token,
    create_platform_mfa_challenge_token,
    create_platform_refresh_token,
    create_refresh_token,
    decode_token,
    decrypt_secret,
    hash_password,
    verify_password,
    verify_totp,
)
from src.identity.lookup import load_identity_by_email
from src.identity.models import Identity, TenantMembership
from src.identity.schemas import ForgotPasswordResponse, MfaSetupResponse
from src.identity.service import (
    AUTH_LOCKOUT_WINDOW_SECONDS,
    AUTH_MAX_FAILED_ATTEMPTS,
    apply_new_password_and_revoke_sessions,
    change_password_with_current,
    confirm_mfa_setup,
    setup_mfa_for_identity,
    write_audit_log,
)
from src.notifications.mailer import send_transactional_email
from src.platform.models import Subscription, SubscriptionPlan, Tenant
from src.platform.schemas import (
    PlatformAuthResponse,
    PlatformConsoleMe,
    PlatformWorkspaceCreateRequest,
    PlatformWorkspaceSummary,
    TenantSignupRequest,
    TenantSignupResponse,
)
from src.platform.service import retired_workspace_slug, signup_tenant

logger = logging.getLogger(__name__)

PLATFORM_SCOPE_ID = uuid.UUID(int=1)
PLATFORM_AUTH_VERSION = 1
USABLE_TENANT_STATUSES = frozenset({"trial", "active"})
DISABLED_TENANT_STATUS = "disabled"
DELETED_TENANT_STATUS = "deleted"


def founder_email() -> str:
    return settings.platform_founder_email.strip().lower()


def is_founder_identity(identity: Identity | None) -> bool:
    if identity is None or identity.deleted_at is not None:
        return False
    return (
        identity.status == "active"
        and identity.is_platform_admin
        and identity.email.strip().lower() == founder_email()
    )


async def ensure_platform_founder(session: AsyncSession) -> None:
    """Promote or create the single founder identity. Never logs the bootstrap password."""
    email = founder_email()
    identity = await load_identity_by_email(session, email)
    password = settings.platform_founder_password.strip()

    others = (
        await session.execute(
            select(Identity).where(
                Identity.is_platform_admin.is_(True),
                Identity.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    for other in others:
        if other.email.strip().lower() != email:
            other.is_platform_admin = False

    if identity is None:
        if not password:
            logger.warning("Platform founder account is not provisioned.")
            return
        identity = Identity(
            email=email,
            full_name="ABsquareHR Founder",
            password_hash=hash_password(password),
            mfa_enabled=False,
            is_platform_admin=True,
            status="active",
            email_verified_at=datetime.now(UTC),
        )
        session.add(identity)
        await session.flush()
        logger.info("Platform founder account created.")
        return

    identity.is_platform_admin = True
    identity.status = "active"
    if identity.email_verified_at is None:
        identity.email_verified_at = datetime.now(UTC)
    await session.flush()


async def _issue_platform_challenge(
    auth_store: AuthVersionStore, identity_id: uuid.UUID
) -> str:
    token = create_platform_mfa_challenge_token(identity_id=identity_id)
    payload = decode_token(token, expected_type="platform_mfa_challenge")
    await auth_store.store_mfa_challenge_jti(
        identity_id, str(payload["jti"]), ttl_seconds=300
    )
    return token


async def assert_platform_mfa_challenge(
    auth_store: AuthVersionStore, challenge_token: str
) -> uuid.UUID:
    payload = decode_token(challenge_token, expected_type="platform_mfa_challenge")
    identity_id = uuid.UUID(str(payload["sub"]))
    current = await auth_store.get_mfa_challenge_jti(identity_id)
    if current is None or current != str(payload.get("jti")):
        raise UnauthorizedError(
            "This MFA challenge is no longer valid. Sign in again.",
            code="MFA_CHALLENGE_STALE",
        )
    return identity_id


async def current_platform_auth_version(
    auth_store: AuthVersionStore, identity_id: uuid.UUID
) -> int:
    current = await auth_store.get_auth_version(PLATFORM_SCOPE_ID, identity_id)
    return current if current is not None else PLATFORM_AUTH_VERSION


async def _issue_platform_session(
    *,
    auth_store: AuthVersionStore,
    identity: Identity,
) -> tuple[PlatformAuthResponse, str]:
    auth_version = await current_platform_auth_version(auth_store, identity.id)
    await auth_store.set_auth_version(PLATFORM_SCOPE_ID, identity.id, auth_version)
    refresh_jti = str(uuid.uuid4())
    await auth_store.store_refresh_jti(
        refresh_jti,
        identity.id,
        ttl_seconds=settings.refresh_token_ttl_days * 86400,
        identity_id=identity.id,
    )
    identity.last_login_at = datetime.now(UTC)
    return (
        PlatformAuthResponse(
            status="authenticated",
            access_token=create_platform_access_token(
                identity_id=identity.id,
                auth_version=auth_version,
            ),
            expires_in_seconds=settings.access_token_ttl_minutes * 60,
        ),
        create_platform_refresh_token(
            identity_id=identity.id,
            auth_version=auth_version,
            jti=refresh_jti,
        ),
    )


async def login_platform_founder(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    email: str,
    password: str,
    client_ip: str,
) -> PlatformAuthResponse:
    normalized = email.strip().lower()
    rl_bucket = f"{client_ip}:{normalized}"
    if await auth_store.get_failed_attempts("platform_login", rl_bucket) >= AUTH_MAX_FAILED_ATTEMPTS:
        from src.core.exceptions import RateLimitError

        raise RateLimitError(
            "Too many failed sign-in attempts. Please wait 5 minutes before trying again.",
            retry_after_seconds=AUTH_LOCKOUT_WINDOW_SECONDS,
        )

    identity = await load_identity_by_email(session, normalized)
    if (
        not is_founder_identity(identity)
        or identity is None
        or identity.email_verified_at is None
        or not verify_password(password, identity.password_hash)
    ):
        await auth_store.record_failed_attempt(
            "platform_login", rl_bucket, ttl_seconds=AUTH_LOCKOUT_WINDOW_SECONDS
        )
        raise UnauthorizedError("Invalid email or password.", code="INVALID_CREDENTIALS")

    await auth_store.clear_failed_attempts("platform_login", rl_bucket)
    challenge = await _issue_platform_challenge(auth_store, identity.id)
    if not identity.mfa_enabled or not identity.mfa_secret_enc:
        await auth_store.clear_mfa_pending_secret(identity.id)
        return PlatformAuthResponse(
            status="mfa_enrollment_required",
            mfa_challenge_token=challenge,
        )
    return PlatformAuthResponse(status="mfa_required", mfa_challenge_token=challenge)


async def verify_platform_mfa(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    challenge_token: str,
    code: str,
    client_ip: str,
) -> tuple[PlatformAuthResponse, str]:
    identity_id = await assert_platform_mfa_challenge(auth_store, challenge_token)
    rl_bucket = f"{client_ip}:{identity_id}"
    if await auth_store.get_failed_attempts("platform_mfa", rl_bucket) >= AUTH_MAX_FAILED_ATTEMPTS:
        from src.core.exceptions import RateLimitError

        raise RateLimitError(
            "Too many invalid authenticator attempts. Please wait 5 minutes before trying again.",
            retry_after_seconds=AUTH_LOCKOUT_WINDOW_SECONDS,
        )

    identity = (
        await session.execute(select(Identity).where(Identity.id == identity_id))
    ).scalar_one_or_none()
    if not is_founder_identity(identity) or identity is None or not identity.mfa_secret_enc:
        raise UnauthorizedError("Invalid email or password.", code="INVALID_CREDENTIALS")
    try:
        secret = decrypt_secret(identity.mfa_secret_enc)
    except Exception as exc:
        raise UnauthorizedError("Invalid verification code.", code="INVALID_MFA_CODE") from exc
    if not verify_totp(secret, code):
        await auth_store.record_failed_attempt(
            "platform_mfa", rl_bucket, ttl_seconds=AUTH_LOCKOUT_WINDOW_SECONDS
        )
        raise UnauthorizedError("Invalid verification code.", code="INVALID_MFA_CODE")

    await auth_store.clear_failed_attempts("platform_mfa", rl_bucket)
    await auth_store.clear_mfa_challenge_jti(identity_id)
    return await _issue_platform_session(auth_store=auth_store, identity=identity)


async def setup_platform_mfa(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    challenge_token: str,
) -> MfaSetupResponse:
    identity_id = await assert_platform_mfa_challenge(auth_store, challenge_token)
    return await setup_mfa_for_identity(session, identity_id, auth_store)


async def confirm_platform_mfa(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    challenge_token: str,
    code: str,
    client_ip: str,
) -> tuple[PlatformAuthResponse, str]:
    identity_id = await assert_platform_mfa_challenge(auth_store, challenge_token)
    await confirm_mfa_setup(session, identity_id, code, auth_store, client_ip=client_ip)
    identity = (
        await session.execute(select(Identity).where(Identity.id == identity_id))
    ).scalar_one()
    if not is_founder_identity(identity):
        raise ForbiddenError("Only the platform founder may use this console.")
    await auth_store.clear_mfa_challenge_jti(identity_id)
    return await _issue_platform_session(auth_store=auth_store, identity=identity)


async def refresh_platform_session(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    refresh_token: str,
) -> tuple[PlatformAuthResponse, str]:
    payload = decode_token(refresh_token, expected_type="platform_refresh")
    old_jti = str(payload["jti"])
    identity_id = uuid.UUID(str(payload["sub"]))
    if not await auth_store.is_refresh_jti_active(old_jti):
        await auth_store.revoke_all_refresh_jtis(identity_id)
        raise UnauthorizedError("Refresh session expired or revoked.", code="REFRESH_REVOKED")
    await auth_store.revoke_refresh_jti(old_jti)
    identity = (
        await session.execute(select(Identity).where(Identity.id == identity_id))
    ).scalar_one_or_none()
    if not is_founder_identity(identity) or identity is None:
        raise UnauthorizedError("Refresh session expired or revoked.", code="REFRESH_REVOKED")
    token_av = int(payload["av"])
    current_av = await auth_store.get_auth_version(PLATFORM_SCOPE_ID, identity_id)
    if current_av is None or current_av != token_av:
        raise UnauthorizedError("Refresh session expired or revoked.", code="REFRESH_REVOKED")
    return await _issue_platform_session(auth_store=auth_store, identity=identity)


async def load_platform_founder(
    session: AsyncSession,
    *,
    identity_id: uuid.UUID,
    auth_version: int,
    auth_store: AuthVersionStore,
) -> Identity:
    current_av = await auth_store.get_auth_version(PLATFORM_SCOPE_ID, identity_id)
    if current_av is None or current_av != auth_version:
        raise UnauthorizedError(
            "Your session permissions were updated or revoked. Please sign in again.",
            code="SESSION_REVOKED",
        )
    identity = (
        await session.execute(select(Identity).where(Identity.id == identity_id))
    ).scalar_one_or_none()
    if not is_founder_identity(identity) or identity is None or not identity.mfa_enabled:
        raise ForbiddenError(
            "Only the platform founder may use this console.",
            code="PLATFORM_FOUNDER_REQUIRED",
        )
    return identity


def console_me(identity: Identity) -> PlatformConsoleMe:
    return PlatformConsoleMe(
        identity_id=identity.id,
        email=identity.email,
        full_name=identity.full_name,
        mfa_enabled=identity.mfa_enabled,
    )


async def _workspace_summary(
    session: AsyncSession, tenant: Tenant
) -> PlatformWorkspaceSummary:
    await activate_tenant_rls(session, tenant_id=tenant.id)
    member_count = int(
        (
            await session.execute(
                select(func.count()).select_from(TenantMembership).where(
                    TenantMembership.tenant_id == tenant.id,
                    TenantMembership.deleted_at.is_(None),
                )
            )
        ).scalar_one()
        or 0
    )
    plan_code = (
        await session.execute(
            select(SubscriptionPlan.code)
            .join(Subscription, Subscription.plan_id == SubscriptionPlan.id)
            .where(Subscription.tenant_id == tenant.id)
            .limit(1)
        )
    ).scalar_one_or_none()
    return PlatformWorkspaceSummary(
        tenant_id=tenant.id,
        slug=tenant.slug,
        name=tenant.name,
        status=tenant.status,
        plan_code=plan_code,
        member_count=member_count,
        created_at=tenant.created_at,
        deleted_at=tenant.deleted_at,
    )


async def list_console_workspaces(session: AsyncSession) -> list[PlatformWorkspaceSummary]:
    tenants = (
        await session.execute(
            select(Tenant)
            .where(Tenant.deleted_at.is_(None), Tenant.status != DELETED_TENANT_STATUS)
            .order_by(Tenant.created_at.desc())
        )
    ).scalars().all()
    return [await _workspace_summary(session, tenant) for tenant in tenants]


async def _load_console_tenant(session: AsyncSession, tenant_id: uuid.UUID) -> Tenant:
    tenant = (
        await session.execute(select(Tenant).where(Tenant.id == tenant_id))
    ).scalar_one_or_none()
    if tenant is None or tenant.deleted_at is not None or tenant.status == DELETED_TENANT_STATUS:
        raise NotFoundError("Workspace not found.")
    return tenant


async def _revoke_tenant_sessions(
    session: AsyncSession, auth_store: AuthVersionStore, tenant_id: uuid.UUID
) -> None:
    await activate_tenant_rls(session, tenant_id=tenant_id)
    memberships = (
        await session.execute(
            select(TenantMembership).where(
                TenantMembership.tenant_id == tenant_id,
                TenantMembership.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    for membership in memberships:
        membership.auth_version += 1
        await auth_store.set_auth_version(tenant_id, membership.identity_id, membership.auth_version)
        await auth_store.revoke_all_refresh_jtis(membership.identity_id)


async def create_console_workspace(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    actor: Identity,
    payload: PlatformWorkspaceCreateRequest,
    ip_address: str | None,
) -> TenantSignupResponse:
    created = await signup_tenant(
        session=session,
        auth_store=auth_store,
        payload=TenantSignupRequest(
            company_name=payload.company_name,
            company_slug=payload.company_slug,
            owner_name=payload.owner_name,
            owner_email=payload.owner_email,
            password=payload.password,
            plan_code=payload.plan_code,
            gstin=payload.gstin,
        ),
        ip_address=ip_address,
    )
    await activate_tenant_rls(session, tenant_id=created.tenant_id)
    await write_audit_log(
        session=session,
        tenant_id=created.tenant_id,
        actor_identity_id=actor.id,
        action="platform.workspace_created",
        entity_type="tenant",
        entity_id=created.tenant_id,
        after_jsonb={"slug": created.tenant_slug, "plan_code": created.plan_code},
        ip_address=ip_address,
    )
    return created


async def set_console_workspace_status(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    actor: Identity,
    tenant_id: uuid.UUID,
    enabled: bool,
    ip_address: str | None,
) -> PlatformWorkspaceSummary:
    tenant = await _load_console_tenant(session, tenant_id)
    before = tenant.status
    tenant.status = "active" if enabled else DISABLED_TENANT_STATUS
    tenant.updated_at = datetime.now(UTC)
    if not enabled:
        await _revoke_tenant_sessions(session, auth_store, tenant.id)
    await activate_tenant_rls(session, tenant_id=tenant.id)
    await write_audit_log(
        session=session,
        tenant_id=tenant.id,
        actor_identity_id=actor.id,
        action="platform.workspace_enabled" if enabled else "platform.workspace_disabled",
        entity_type="tenant",
        entity_id=tenant.id,
        before_jsonb={"status": before},
        after_jsonb={"status": tenant.status},
        ip_address=ip_address,
    )
    return await _workspace_summary(session, tenant)


async def delete_console_workspace(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    actor: Identity,
    tenant_id: uuid.UUID,
    ip_address: str | None,
) -> PlatformWorkspaceSummary:
    tenant = await _load_console_tenant(session, tenant_id)
    before = tenant.status
    tenant.status = DELETED_TENANT_STATUS
    tenant.deleted_at = datetime.now(UTC)
    tenant.updated_at = tenant.deleted_at
    # Free the public slug so the founder can recreate a workspace with the same URL.
    tenant.slug = retired_workspace_slug(tenant.slug, tenant.id)
    await _revoke_tenant_sessions(session, auth_store, tenant.id)
    await activate_tenant_rls(session, tenant_id=tenant.id)
    await write_audit_log(
        session=session,
        tenant_id=tenant.id,
        actor_identity_id=actor.id,
        action="platform.workspace_deleted",
        entity_type="tenant",
        entity_id=tenant.id,
        before_jsonb={"status": before},
        after_jsonb={"status": tenant.status},
        ip_address=ip_address,
    )
    return PlatformWorkspaceSummary(
        tenant_id=tenant.id,
        slug=tenant.slug,
        name=tenant.name,
        status=tenant.status,
        plan_code=None,
        member_count=0,
        created_at=tenant.created_at,
        deleted_at=tenant.deleted_at,
    )


async def enter_console_workspace(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    actor: Identity,
    tenant_id: uuid.UUID,
    ip_address: str | None,
    audit: bool = True,
) -> tuple[str, str]:
    tenant = await _load_console_tenant(session, tenant_id)
    await activate_identity_rls(session, identity_id=actor.id)
    current_workspace_av = await auth_store.get_auth_version(tenant.id, actor.id)
    workspace_auth_version = (
        current_workspace_av if current_workspace_av is not None else PLATFORM_AUTH_VERSION
    )
    await auth_store.set_auth_version(tenant.id, actor.id, workspace_auth_version)
    refresh_jti = str(uuid.uuid4())
    await auth_store.store_refresh_jti(
        refresh_jti,
        actor.id,
        ttl_seconds=settings.refresh_token_ttl_days * 86400,
        identity_id=actor.id,
    )
    await activate_tenant_rls(session, tenant_id=tenant.id)
    if audit:
        await write_audit_log(
            session=session,
            tenant_id=tenant.id,
            actor_identity_id=actor.id,
            action="platform.workspace_entered",
            entity_type="tenant",
            entity_id=tenant.id,
            ip_address=ip_address,
        )
    access = create_access_token(
        identity_id=actor.id,
        tenant_id=tenant.id,
        membership_id=actor.id,
        auth_version=workspace_auth_version,
        active_role="company_owner",
        platform_admin=True,
    )
    refresh = create_refresh_token(
        identity_id=actor.id,
        tenant_id=tenant.id,
        membership_id=actor.id,
        auth_version=workspace_auth_version,
        jti=refresh_jti,
        active_role="company_owner",
        platform_admin=True,
    )
    return access, refresh


def _platform_reset_key(email_norm: str) -> str:
    return f"platform:{email_norm}"


async def _deliver_platform_password_reset_email(*, to_email: str, reset_code: str) -> bool:
    safe_code = html.escape(reset_code)
    subject = "Your ABsquareHR platform password reset code"
    text_body = (
        "A password reset was requested for your ABsquareHR platform owner account.\n\n"
        f"Reset code: {reset_code}\n\n"
        "This code expires in 15 minutes. If you did not request a reset, you can ignore this email.\n"
    )
    html_body = (
        "<p>A password reset was requested for your ABsquareHR platform owner account.</p>"
        f"<p>Reset code: <strong>{safe_code}</strong></p>"
        "<p>This code expires in 15 minutes. If you did not request a reset, you can ignore this email.</p>"
    )
    result = await asyncio.to_thread(
        send_transactional_email,
        to_email=to_email,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
    )
    return result.status in {"sent", "logged"}


async def request_platform_password_reset(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    email: str,
    client_ip: str = "unknown",
) -> ForgotPasswordResponse:
    normalized = email.strip().lower()
    rl_bucket = f"{client_ip}:{normalized}"
    if await auth_store.get_failed_attempts("platform_forgot_pw", rl_bucket) >= 10:
        raise RateLimitError(
            "Too many password reset requests. Please wait 5 minutes before trying again.",
            retry_after_seconds=AUTH_LOCKOUT_WINDOW_SECONDS,
        )
    await auth_store.record_failed_attempt(
        "platform_forgot_pw", rl_bucket, ttl_seconds=AUTH_LOCKOUT_WINDOW_SECONDS
    )

    generic_msg = (
        "If an active platform owner account exists for this email, "
        "a password reset code has been sent to that address."
    )
    identity = await load_identity_by_email(session, normalized)
    if (
        is_founder_identity(identity)
        and identity is not None
        and identity.email_verified_at is not None
    ):
        raw_token = secrets.token_urlsafe(24)
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        await auth_store.store_password_reset_hash(
            _platform_reset_key(normalized), token_hash, ttl_seconds=900
        )
        delivered = await _deliver_platform_password_reset_email(
            to_email=identity.email, reset_code=raw_token
        )
        if not delivered:
            await auth_store.clear_password_reset_hash(_platform_reset_key(normalized))
            logger.warning("Platform password reset email delivery failed")

    return ForgotPasswordResponse(
        status="reset_dispatched",
        message=generic_msg,
        expires_in_seconds=900,
        debug_reset_token=None,
    )


async def reset_platform_password_with_token(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    email: str,
    reset_token: str,
    new_password: str,
    client_ip: str = "unknown",
) -> dict[str, str]:
    normalized = email.strip().lower()
    rl_bucket = f"{client_ip}:{normalized}"
    if (
        await auth_store.get_failed_attempts("platform_pw_reset_verify", rl_bucket)
        >= AUTH_MAX_FAILED_ATTEMPTS
    ):
        raise RateLimitError(
            "Too many invalid password reset attempts. Please wait 5 minutes before trying again.",
            retry_after_seconds=AUTH_LOCKOUT_WINDOW_SECONDS,
        )

    stored_hash = await auth_store.get_password_reset_hash(_platform_reset_key(normalized))
    candidate_hash = hashlib.sha256(reset_token.strip().encode("utf-8")).hexdigest()
    if stored_hash is None or not secrets.compare_digest(stored_hash, candidate_hash):
        await auth_store.record_failed_attempt(
            "platform_pw_reset_verify", rl_bucket, ttl_seconds=AUTH_LOCKOUT_WINDOW_SECONDS
        )
        raise UnauthorizedError("Invalid or expired password reset token.", code="INVALID_RESET_TOKEN")

    identity = await load_identity_by_email(session, normalized)
    if not is_founder_identity(identity) or identity is None:
        raise UnauthorizedError("Invalid or expired password reset token.", code="INVALID_RESET_TOKEN")

    await apply_new_password_and_revoke_sessions(
        session=session,
        auth_store=auth_store,
        identity=identity,
        new_password=new_password,
        client_ip=client_ip,
        audit_action="platform.password_reset_completed",
    )
    await auth_store.clear_password_reset_hash(_platform_reset_key(normalized))
    await auth_store.clear_failed_attempts("platform_pw_reset_verify", rl_bucket)
    await auth_store.clear_failed_attempts("platform_login", rl_bucket)
    return {"status": "password_reset"}


async def change_platform_password(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    identity_id: uuid.UUID,
    current_password: str,
    new_password: str,
    client_ip: str = "unknown",
) -> dict[str, str]:
    identity = (
        await session.execute(select(Identity).where(Identity.id == identity_id))
    ).scalar_one_or_none()
    if not is_founder_identity(identity) or identity is None:
        raise ForbiddenError("Only the platform founder may use this console.")
    return await change_password_with_current(
        session=session,
        auth_store=auth_store,
        identity_id=identity_id,
        current_password=current_password,
        new_password=new_password,
        client_ip=client_ip,
    )
