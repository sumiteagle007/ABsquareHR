"""Authentication, workspace switching, MFA, and session service logic."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.database import TenantContext, activate_identity_rls, activate_tenant_rls
from src.core.exceptions import ForbiddenError, UnauthorizedError
from src.core.redis import AuthVersionStore
from src.core.security import (
    create_access_token,
    create_mfa_challenge_token,
    create_refresh_token,
    decode_token,
    decrypt_secret,
    encrypt_secret,
    generate_mfa_secret,
    get_totp_uri,
    verify_password,
    verify_totp,
)
from src.identity.models import AuditLog, Identity, Role, TenantMembership, UserRoleAssignment
from src.identity.schemas import (
    AuthMeResponse,
    AuthTokenResponse,
    MfaSetupResponse,
    SetupChecklistItem,
    WorkspaceSummary,
)
from src.platform.models import Tenant


async def _load_workspaces_for_identity(
    session: AsyncSession, identity_id: uuid.UUID
) -> list[WorkspaceSummary]:
    """Query tenant memberships & role metadata (platform login context)."""
    await activate_identity_rls(session, identity_id=identity_id)
    stmt = (
        select(TenantMembership, Tenant)
        .join(Tenant, Tenant.id == TenantMembership.tenant_id)
        .where(
            TenantMembership.identity_id == identity_id,
            TenantMembership.status == "active",
            TenantMembership.deleted_at.is_(None),
            Tenant.deleted_at.is_(None),
        )
    )
    rows = (await session.execute(stmt)).all()
    summaries: list[WorkspaceSummary] = []
    for membership, tenant in rows:
        await activate_tenant_rls(session, tenant_id=tenant.id)
        role_stmt = (
            select(Role)
            .join(
                UserRoleAssignment,
                (UserRoleAssignment.role_id == Role.id)
                & (UserRoleAssignment.tenant_id == Role.tenant_id),
            )
            .where(
                UserRoleAssignment.tenant_id == tenant.id,
                UserRoleAssignment.membership_id == membership.id,
                UserRoleAssignment.deleted_at.is_(None),
            )
        )
        roles = (await session.execute(role_stmt)).scalars().all()
        summaries.append(
            WorkspaceSummary(
                tenant_id=tenant.id,
                tenant_slug=tenant.slug,
                tenant_name=tenant.name,
                membership_id=membership.id,
                role_codes=[r.code for r in roles],
                requires_mfa=any(r.requires_mfa for r in roles),
            )
        )
    return summaries


async def _issue_tokens_for_workspace(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    identity: Identity,
    workspace: WorkspaceSummary,
) -> tuple[AuthTokenResponse, str]:
    await activate_tenant_rls(session, tenant_id=workspace.tenant_id)
    membership = (
        await session.execute(
            select(TenantMembership).where(
                TenantMembership.id == workspace.membership_id,
                TenantMembership.tenant_id == workspace.tenant_id,
            )
        )
    ).scalar_one()

    await auth_store.set_auth_version(workspace.tenant_id, identity.id, membership.auth_version)
    refresh_jti = str(uuid.uuid4())
    await auth_store.store_refresh_jti(
        refresh_jti,
        membership.id,
        ttl_seconds=settings.refresh_token_ttl_days * 86400,
    )

    access_token = create_access_token(
        identity_id=identity.id,
        tenant_id=workspace.tenant_id,
        membership_id=membership.id,
        auth_version=membership.auth_version,
    )
    refresh_token = create_refresh_token(
        identity_id=identity.id,
        tenant_id=workspace.tenant_id,
        membership_id=membership.id,
        auth_version=membership.auth_version,
        jti=refresh_jti,
    )
    identity.last_login_at = datetime.now(UTC)

    return (
        AuthTokenResponse(
            status="authenticated",
            access_token=access_token,
            expires_in_seconds=settings.access_token_ttl_minutes * 60,
            workspaces=[workspace],
        ),
        refresh_token,
    )


async def login_with_password(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    email: str,
    password: str,
    tenant_slug: str | None,
) -> tuple[AuthTokenResponse, str | None]:
    """Authenticate against global identities, enforce role/global MFA, and return workspace/JWT."""
    normalized = email.strip().lower()
    identity = (
        await session.execute(
            select(Identity).where(Identity.email == normalized, Identity.deleted_at.is_(None))
        )
    ).scalar_one_or_none()

    if identity is None or identity.status != "active" or not verify_password(password, identity.password_hash):
        raise UnauthorizedError("Invalid email or password.", code="INVALID_CREDENTIALS")

    workspaces = await _load_workspaces_for_identity(session, identity.id)
    if not workspaces:
        raise ForbiddenError("No active company workspace found for this account.", code="NO_WORKSPACE")

    selected: WorkspaceSummary | None = None
    if tenant_slug:
        selected = next((w for w in workspaces if w.tenant_slug == tenant_slug), None)
        if selected is None:
            raise ForbiddenError("You do not belong to the requested workspace.", code="WORKSPACE_NOT_FOUND")
    elif len(workspaces) == 1:
        selected = workspaces[0]

    if selected is None:
        # Multi-tenant user picks a workspace; issue challenge token to complete switch cleanly
        challenge = create_mfa_challenge_token(identity_id=identity.id, tenant_id=None)
        return (
            AuthTokenResponse(
                status="select_workspace",
                mfa_challenge_token=challenge,
                workspaces=workspaces,
            ),
            None,
        )

    mfa_required = identity.mfa_enabled or selected.requires_mfa
    if mfa_required:
        challenge = create_mfa_challenge_token(identity_id=identity.id, tenant_id=selected.tenant_id)
        if not identity.mfa_enabled or not identity.mfa_secret_enc:
            return (
                AuthTokenResponse(
                    status="mfa_enrollment_required",
                    mfa_challenge_token=challenge,
                    workspaces=[selected],
                ),
                None,
            )
        return (
            AuthTokenResponse(
                status="mfa_required",
                mfa_challenge_token=challenge,
                workspaces=[selected],
            ),
            None,
        )

    return await _issue_tokens_for_workspace(
        session=session,
        auth_store=auth_store,
        identity=identity,
        workspace=selected,
    )


async def verify_mfa_challenge(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    challenge_token: str,
    code: str,
) -> tuple[AuthTokenResponse, str]:
    payload = decode_token(challenge_token, expected_type="mfa_challenge")
    identity_id = uuid.UUID(str(payload["sub"]))
    tid_raw = payload.get("tid")
    if not tid_raw:
        raise UnauthorizedError("Workspace selection is required before MFA verification.")
    tenant_id = uuid.UUID(str(tid_raw))

    identity = (
        await session.execute(select(Identity).where(Identity.id == identity_id))
    ).scalar_one_or_none()
    if identity is None or not identity.mfa_secret_enc:
        raise UnauthorizedError("MFA is not configured for this account.")

    secret = decrypt_secret(identity.mfa_secret_enc)
    if not verify_totp(secret, code):
        raise UnauthorizedError("Invalid 6-digit authentication code.", code="INVALID_MFA_CODE")

    workspaces = await _load_workspaces_for_identity(session, identity.id)
    selected = next((w for w in workspaces if w.tenant_id == tenant_id), None)
    if selected is None:
        raise ForbiddenError("Workspace membership is no longer active.")

    return await _issue_tokens_for_workspace(
        session=session,
        auth_store=auth_store,
        identity=identity,
        workspace=selected,
    )


async def setup_mfa_for_identity(session: AsyncSession, identity_id: uuid.UUID) -> MfaSetupResponse:
    identity = (await session.execute(select(Identity).where(Identity.id == identity_id))).scalar_one()
    secret = generate_mfa_secret()
    identity.mfa_secret_enc = encrypt_secret(secret)
    return MfaSetupResponse(secret=secret, otpauth_uri=get_totp_uri(secret, identity.email))


async def confirm_mfa_setup(session: AsyncSession, identity_id: uuid.UUID, code: str) -> None:
    identity = (await session.execute(select(Identity).where(Identity.id == identity_id))).scalar_one()
    if not identity.mfa_secret_enc:
        raise UnauthorizedError("Initialize MFA setup before verifying.")
    if not verify_totp(decrypt_secret(identity.mfa_secret_enc), code):
        raise UnauthorizedError("Invalid verification code.", code="INVALID_MFA_CODE")
    identity.mfa_enabled = True


async def switch_tenant_workspace(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    identity_id: uuid.UUID,
    target_tenant_id: uuid.UUID,
) -> tuple[AuthTokenResponse, str | None]:
    identity = (await session.execute(select(Identity).where(Identity.id == identity_id))).scalar_one()
    workspaces = await _load_workspaces_for_identity(session, identity_id)
    selected = next((w for w in workspaces if w.tenant_id == target_tenant_id), None)
    if selected is None:
        raise ForbiddenError("You do not have access to the selected workspace.")

    if identity.mfa_enabled or selected.requires_mfa:
        challenge = create_mfa_challenge_token(identity_id=identity.id, tenant_id=selected.tenant_id)
        status_str = "mfa_required" if identity.mfa_enabled else "mfa_enrollment_required"
        return (
            AuthTokenResponse(status=status_str, mfa_challenge_token=challenge, workspaces=[selected]),
            None,
        )

    return await _issue_tokens_for_workspace(
        session=session,
        auth_store=auth_store,
        identity=identity,
        workspace=selected,
    )


async def refresh_session(
    *,
    session: AsyncSession,
    auth_store: AuthVersionStore,
    refresh_token: str,
) -> tuple[AuthTokenResponse, str]:
    payload = decode_token(refresh_token, expected_type="refresh")
    old_jti = str(payload["jti"])
    if not await auth_store.is_refresh_jti_active(old_jti):
        raise UnauthorizedError("Refresh session expired or revoked.", code="REFRESH_REVOKED")

    identity_id = uuid.UUID(str(payload["sub"]))
    tenant_id = uuid.UUID(str(payload["tid"]))
    await auth_store.revoke_refresh_jti(old_jti)

    identity = (await session.execute(select(Identity).where(Identity.id == identity_id))).scalar_one()
    workspaces = await _load_workspaces_for_identity(session, identity_id)
    selected = next((w for w in workspaces if w.tenant_id == tenant_id), None)
    if selected is None:
        raise UnauthorizedError("Workspace membership is no longer active.")

    return await _issue_tokens_for_workspace(
        session=session,
        auth_store=auth_store,
        identity=identity,
        workspace=selected,
    )


async def build_auth_me(
    *,
    tenant_session: AsyncSession,
    ctx: TenantContext,
) -> AuthMeResponse:
    from sqlalchemy import func

    from src.attendance.models import Shift
    from src.employees.models import Employee
    from src.identity.dependencies import load_actor_grants
    from src.leave.models import LeaveType
    from src.org.models import Branch
    from src.payroll.models import PayrollRun

    identity = (
        await tenant_session.execute(select(Identity).where(Identity.id == ctx.identity_id))
    ).scalar_one()
    tenant = (
        await tenant_session.execute(select(Tenant).where(Tenant.id == ctx.tenant_id))
    ).scalar_one()

    grants = await load_actor_grants(tenant_session, ctx)
    perms: set[str] = set()
    flags: set[str] = set()
    role_codes: list[str] = []
    for g in grants:
        role_codes.append(g.role_code)
        perms.update(g.permissions)
        flags.update(g.sensitive_flags)

    linked_emp_id = (
        await tenant_session.execute(
            select(Employee.id)
            .where(
                Employee.tenant_id == ctx.tenant_id,
                Employee.membership_id == ctx.membership_id,
                Employee.deleted_at.is_(None),
            )
            .limit(1)
        )
    ).scalar_one_or_none()

    branch_cnt = int(
        (
            await tenant_session.execute(
                select(func.count()).select_from(Branch).where(
                    Branch.tenant_id == ctx.tenant_id, Branch.deleted_at.is_(None)
                )
            )
        ).scalar_one()
        or 0
    )
    shift_cnt = int(
        (
            await tenant_session.execute(
                select(func.count()).select_from(Shift).where(
                    Shift.tenant_id == ctx.tenant_id, Shift.deleted_at.is_(None)
                )
            )
        ).scalar_one()
        or 0
    )
    leave_cnt = int(
        (
            await tenant_session.execute(
                select(func.count()).select_from(LeaveType).where(
                    LeaveType.tenant_id == ctx.tenant_id, LeaveType.deleted_at.is_(None)
                )
            )
        ).scalar_one()
        or 0
    )
    emp_cnt = int(
        (
            await tenant_session.execute(
                select(func.count()).select_from(Employee).where(
                    Employee.tenant_id == ctx.tenant_id, Employee.deleted_at.is_(None)
                )
            )
        ).scalar_one()
        or 0
    )
    run_cnt = int(
        (
            await tenant_session.execute(
                select(func.count()).select_from(PayrollRun).where(
                    PayrollRun.tenant_id == ctx.tenant_id, PayrollRun.deleted_at.is_(None)
                )
            )
        ).scalar_one()
        or 0
    )

    checklist = [
        SetupChecklistItem(
            id="legal_entity",
            title="Legal Entity, Workspace & Default RBAC Templates Provisioned",
            completed=True,
            phase="Organization",
        ),
        SetupChecklistItem(
            id="org_policies",
            title="Branches, Departments, Shifts & Leave Policies Configured",
            completed=(branch_cnt > 0 and shift_cnt > 0 and leave_cnt > 0),
            phase="Policies & Shifts",
        ),
        SetupChecklistItem(
            id="employee_import",
            title="Employees Onboarded / Bulk Imported into Directory",
            completed=(emp_cnt > 1),
            phase="Workforce",
        ),
        SetupChecklistItem(
            id="dry_run_payroll",
            title="Run First Sandbox Dry-Run or Live Monthly Payroll",
            completed=(run_cnt > 0),
            phase="India Payroll",
        ),
    ]

    return AuthMeResponse(
        identity_id=identity.id,
        email=identity.email,
        full_name=identity.full_name,
        mfa_enabled=identity.mfa_enabled,
        tenant_id=tenant.id,
        tenant_slug=tenant.slug,
        tenant_name=tenant.name,
        multi_entity_enabled=tenant.multi_entity_enabled,
        membership_id=ctx.membership_id,
        employee_id=linked_emp_id,
        role_codes=role_codes,
        permissions=sorted(perms),
        sensitive_flags=sorted(flags),
        workspaces=[
            WorkspaceSummary(
                tenant_id=tenant.id,
                tenant_slug=tenant.slug,
                tenant_name=tenant.name,
                membership_id=ctx.membership_id,
                role_codes=role_codes,
                requires_mfa=identity.mfa_enabled or ctx.support_grant_id is not None,
            )
        ],
        setup_checklist=checklist,
        server_time_utc=datetime.now(UTC),
    )


async def write_audit_log(
    *,
    session: AsyncSession,
    tenant_id: uuid.UUID,
    actor_identity_id: uuid.UUID | None,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | None = None,
    before_jsonb: dict[str, object] | None = None,
    after_jsonb: dict[str, object] | None = None,
    ip_address: str | None = None,
    support_grant_id: uuid.UUID | None = None,
) -> None:
    """Append an immutable entry to audit_logs."""
    session.add(
        AuditLog(
            tenant_id=tenant_id,
            actor_identity_id=actor_identity_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            before_jsonb=before_jsonb,
            after_jsonb=after_jsonb,
            ip_address=ip_address,
            support_grant_id=support_grant_id,
        )
    )
