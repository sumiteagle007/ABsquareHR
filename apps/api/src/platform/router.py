"""Platform HTTP endpoints: self-serve signup, plans, and consent-based Support Access."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Cookie, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.client_ip import extract_client_ip
from src.core.config import settings
from src.core.database import TenantContext, get_platform_db
from src.core.exceptions import RateLimitError, UnauthorizedError
from src.core.redis import AuthVersionStore, get_auth_store
from src.core.security import decode_token
from src.identity.dependencies import get_current_context, get_tenant_db, require_permission
from src.identity.models import Identity
from src.identity.schemas import ForgotPasswordResponse, MfaSetupResponse
from src.platform.console import (
    change_platform_password,
    confirm_platform_mfa,
    console_me,
    create_console_workspace,
    delete_console_workspace,
    enter_console_workspace,
    list_console_workspaces,
    load_platform_founder,
    login_platform_founder,
    refresh_platform_session,
    request_platform_password_reset,
    reset_platform_password_with_token,
    set_console_workspace_status,
    setup_platform_mfa,
    verify_platform_mfa,
)
from src.platform.dependencies import PlatformAdminContext, get_platform_admin_context
from src.platform.schemas import (
    PlanSummary,
    PlatformAuthResponse,
    PlatformChangePasswordRequest,
    PlatformConsoleMe,
    PlatformForgotPasswordRequest,
    PlatformLoginRequest,
    PlatformMfaRequest,
    PlatformMfaSetupRequest,
    PlatformResetPasswordRequest,
    PlatformWorkspaceCreateRequest,
    PlatformWorkspaceEnterResponse,
    PlatformWorkspaceSummary,
    SupportAccessAssumeResponse,
    SupportAccessGrantCreateRequest,
    SupportAccessGrantResponse,
    TenantSignupRequest,
    TenantSignupResponse,
    TenantSignupVerifyRequest,
)
from src.platform.service import (
    assume_support_grant,
    create_support_grant,
    list_plans,
    list_support_grants,
    revoke_support_grant,
    verify_signup_email,
)
from src.platform.takeout import export_tenant_data_takeout_zip

router = APIRouter(tags=["Platform & Support Access"])

_PLATFORM_REFRESH_COOKIE = "absquarehr_platform_refresh_token"


def _clear_platform_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=_PLATFORM_REFRESH_COOKIE,
        path="/api/v1/platform/auth",
        secure=settings.use_secure_cookies,
        httponly=True,
        samesite="lax",
    )


def _set_platform_refresh_cookie(response: Response, refresh_token: str | None) -> None:
    if refresh_token is None:
        return
    response.set_cookie(
        key=_PLATFORM_REFRESH_COOKIE,
        value=refresh_token,
        httponly=True,
        secure=settings.use_secure_cookies,
        samesite="lax",
        max_age=settings.refresh_token_ttl_days * 86400,
        path="/api/v1/platform/auth",
    )


async def _require_founder(
    ctx: PlatformAdminContext,
    session: AsyncSession,
    auth_store: AuthVersionStore,
) -> Identity:
    return await load_platform_founder(
        session,
        identity_id=ctx.identity_id,
        auth_version=ctx.auth_version,
        auth_store=auth_store,
    )


@router.get("/platform/plans", response_model=list[PlanSummary])
async def get_plans(session: AsyncSession = Depends(get_platform_db, scope="function")) -> list[PlanSummary]:
    return await list_plans(session)


@router.post("/platform/auth/login", response_model=PlatformAuthResponse)
async def platform_login(
    payload: PlatformLoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> PlatformAuthResponse:
    return await login_platform_founder(
        session=session,
        auth_store=auth_store,
        email=payload.email,
        password=payload.password,
        client_ip=extract_client_ip(request),
    )


@router.post("/platform/auth/mfa/setup", response_model=MfaSetupResponse)
async def platform_mfa_setup(
    payload: PlatformMfaSetupRequest,
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> MfaSetupResponse:
    return await setup_platform_mfa(
        session=session,
        auth_store=auth_store,
        challenge_token=payload.mfa_challenge_token,
    )


@router.post("/platform/auth/mfa/confirm", response_model=PlatformAuthResponse)
async def platform_mfa_confirm(
    payload: PlatformMfaRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> PlatformAuthResponse:
    token_res, refresh_token = await confirm_platform_mfa(
        session=session,
        auth_store=auth_store,
        challenge_token=payload.mfa_challenge_token,
        code=payload.code,
        client_ip=extract_client_ip(request),
    )
    _set_platform_refresh_cookie(response, refresh_token)
    return token_res


@router.post("/platform/auth/mfa/verify", response_model=PlatformAuthResponse)
async def platform_mfa_verify(
    payload: PlatformMfaRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> PlatformAuthResponse:
    token_res, refresh_token = await verify_platform_mfa(
        session=session,
        auth_store=auth_store,
        challenge_token=payload.mfa_challenge_token,
        code=payload.code,
        client_ip=extract_client_ip(request),
    )
    _set_platform_refresh_cookie(response, refresh_token)
    return token_res


@router.post("/platform/auth/refresh", response_model=PlatformAuthResponse)
async def platform_refresh(
    response: Response,
    absquarehr_platform_refresh_token: str | None = Cookie(default=None),
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> PlatformAuthResponse:
    if not absquarehr_platform_refresh_token:
        raise UnauthorizedError("No refresh cookie present.")
    token_res, new_refresh = await refresh_platform_session(
        session=session,
        auth_store=auth_store,
        refresh_token=absquarehr_platform_refresh_token,
    )
    _set_platform_refresh_cookie(response, new_refresh)
    return token_res


@router.post("/platform/auth/logout")
async def platform_logout(
    response: Response,
    absquarehr_platform_refresh_token: str | None = Cookie(default=None),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> dict[str, str]:
    if absquarehr_platform_refresh_token:
        try:
            payload = decode_token(absquarehr_platform_refresh_token, expected_type="platform_refresh")
            await auth_store.revoke_refresh_jti(str(payload["jti"]))
        except UnauthorizedError:
            pass
    _clear_platform_refresh_cookie(response)
    return {"status": "logged_out"}


@router.post("/platform/auth/forgot-password", response_model=ForgotPasswordResponse)
async def platform_forgot_password(
    payload: PlatformForgotPasswordRequest,
    request: Request,
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> ForgotPasswordResponse:
    return await request_platform_password_reset(
        session=session,
        auth_store=auth_store,
        email=payload.email,
        client_ip=extract_client_ip(request),
    )


@router.post("/platform/auth/reset-password")
async def platform_reset_password(
    payload: PlatformResetPasswordRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> dict[str, str]:
    result = await reset_platform_password_with_token(
        session=session,
        auth_store=auth_store,
        email=payload.email,
        reset_token=payload.reset_token,
        new_password=payload.new_password,
        client_ip=extract_client_ip(request),
    )
    _clear_platform_refresh_cookie(response)
    return result


@router.post("/platform/auth/change-password")
async def platform_change_password(
    payload: PlatformChangePasswordRequest,
    request: Request,
    response: Response,
    ctx: PlatformAdminContext = Depends(get_platform_admin_context),
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> dict[str, str]:
    await _require_founder(ctx, session, auth_store)
    result = await change_platform_password(
        session=session,
        auth_store=auth_store,
        identity_id=ctx.identity_id,
        current_password=payload.current_password,
        new_password=payload.new_password,
        client_ip=extract_client_ip(request),
    )
    _clear_platform_refresh_cookie(response)
    return result


@router.get("/platform/console/me", response_model=PlatformConsoleMe)
async def platform_console_me(
    ctx: PlatformAdminContext = Depends(get_platform_admin_context),
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> PlatformConsoleMe:
    return console_me(await _require_founder(ctx, session, auth_store))


@router.get("/platform/console/workspaces", response_model=list[PlatformWorkspaceSummary])
async def platform_console_workspaces(
    ctx: PlatformAdminContext = Depends(get_platform_admin_context),
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> list[PlatformWorkspaceSummary]:
    await _require_founder(ctx, session, auth_store)
    return await list_console_workspaces(session)


@router.post("/platform/console/workspaces", response_model=TenantSignupResponse, status_code=201)
async def platform_console_create_workspace(
    payload: PlatformWorkspaceCreateRequest,
    request: Request,
    ctx: PlatformAdminContext = Depends(get_platform_admin_context),
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> TenantSignupResponse:
    actor = await _require_founder(ctx, session, auth_store)
    return await create_console_workspace(
        session=session,
        auth_store=auth_store,
        actor=actor,
        payload=payload,
        ip_address=extract_client_ip(request),
    )


@router.post("/platform/console/workspaces/{tenant_id}/disable", response_model=PlatformWorkspaceSummary)
async def platform_console_disable_workspace(
    tenant_id: uuid.UUID,
    request: Request,
    ctx: PlatformAdminContext = Depends(get_platform_admin_context),
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> PlatformWorkspaceSummary:
    actor = await _require_founder(ctx, session, auth_store)
    return await set_console_workspace_status(
        session=session,
        auth_store=auth_store,
        actor=actor,
        tenant_id=tenant_id,
        enabled=False,
        ip_address=extract_client_ip(request),
    )


@router.post("/platform/console/workspaces/{tenant_id}/enable", response_model=PlatformWorkspaceSummary)
async def platform_console_enable_workspace(
    tenant_id: uuid.UUID,
    request: Request,
    ctx: PlatformAdminContext = Depends(get_platform_admin_context),
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> PlatformWorkspaceSummary:
    actor = await _require_founder(ctx, session, auth_store)
    return await set_console_workspace_status(
        session=session,
        auth_store=auth_store,
        actor=actor,
        tenant_id=tenant_id,
        enabled=True,
        ip_address=extract_client_ip(request),
    )


@router.delete("/platform/console/workspaces/{tenant_id}", response_model=PlatformWorkspaceSummary)
async def platform_console_delete_workspace(
    tenant_id: uuid.UUID,
    request: Request,
    ctx: PlatformAdminContext = Depends(get_platform_admin_context),
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> PlatformWorkspaceSummary:
    actor = await _require_founder(ctx, session, auth_store)
    return await delete_console_workspace(
        session=session,
        auth_store=auth_store,
        actor=actor,
        tenant_id=tenant_id,
        ip_address=extract_client_ip(request),
    )


@router.post(
    "/platform/console/workspaces/{tenant_id}/enter",
    response_model=PlatformWorkspaceEnterResponse,
)
async def platform_console_enter_workspace(
    tenant_id: uuid.UUID,
    request: Request,
    response: Response,
    ctx: PlatformAdminContext = Depends(get_platform_admin_context),
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> PlatformWorkspaceEnterResponse:
    actor = await _require_founder(ctx, session, auth_store)
    access, refresh = await enter_console_workspace(
        session=session,
        auth_store=auth_store,
        actor=actor,
        tenant_id=tenant_id,
        ip_address=extract_client_ip(request),
    )
    from src.identity.router import _set_refresh_cookie
    from src.platform.models import Tenant

    _set_refresh_cookie(response, refresh)
    tenant = (await session.execute(select(Tenant).where(Tenant.id == tenant_id))).scalar_one()
    return PlatformWorkspaceEnterResponse(
        access_token=access,
        expires_in_seconds=settings.access_token_ttl_minutes * 60,
        tenant_id=tenant.id,
        tenant_slug=tenant.slug,
        tenant_name=tenant.name,
    )


@router.post("/platform/signup", response_model=TenantSignupResponse, status_code=201)
async def tenant_signup(
    payload: TenantSignupRequest,
    request: Request,
    ctx: PlatformAdminContext = Depends(get_platform_admin_context),
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> TenantSignupResponse:
    actor = await _require_founder(ctx, session, auth_store)
    client_ip = extract_client_ip(request)
    if await auth_store.get_failed_attempts("signup", client_ip) >= 5:
        raise RateLimitError(
            "Too many workspace signup attempts. Please wait before trying again.",
            retry_after_seconds=3600,
        )
    await auth_store.record_failed_attempt("signup", client_ip, ttl_seconds=3600)
    return await create_console_workspace(
        session=session,
        auth_store=auth_store,
        actor=actor,
        payload=PlatformWorkspaceCreateRequest(
            company_name=payload.company_name,
            company_slug=payload.company_slug,
            owner_name=payload.owner_name,
            owner_email=payload.owner_email,
            password=payload.password,
            plan_code=payload.plan_code,
            gstin=payload.gstin,
        ),
        ip_address=client_ip,
    )


@router.post("/platform/signup/verify", response_model=TenantSignupResponse)
async def tenant_signup_verify(
    payload: TenantSignupVerifyRequest,
    session: AsyncSession = Depends(get_platform_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> TenantSignupResponse:
    return await verify_signup_email(session=session, auth_store=auth_store, payload=payload)


@router.get("/support-access", response_model=list[SupportAccessGrantResponse])
async def get_support_access_grants(
    ctx: TenantContext = Depends(require_permission("support_access.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[SupportAccessGrantResponse]:
    return await list_support_grants(session=session, ctx=ctx)


@router.post("/support-access", response_model=SupportAccessGrantResponse, status_code=201)
async def grant_support_access(
    payload: SupportAccessGrantCreateRequest,
    request: Request,
    ctx: TenantContext = Depends(require_permission("support_access.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> SupportAccessGrantResponse:
    client_ip = request.client.host if request.client else None
    return await create_support_grant(
        session=session,
        ctx=ctx,
        payload=payload,
        ip_address=client_ip,
    )


@router.delete("/support-access/{grant_id}", response_model=SupportAccessGrantResponse)
async def delete_support_access(
    grant_id: uuid.UUID,
    request: Request,
    ctx: TenantContext = Depends(require_permission("support_access.delete")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> SupportAccessGrantResponse:
    client_ip = request.client.host if request.client else None
    return await revoke_support_grant(
        session=session,
        ctx=ctx,
        grant_id=grant_id,
        ip_address=client_ip,
    )


@router.post("/support-access/{grant_id}/assume", response_model=SupportAccessAssumeResponse)
async def assume_support_access(
    grant_id: uuid.UUID,
    request: Request,
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_platform_db, scope="function"),
) -> SupportAccessAssumeResponse:
    client_ip = request.client.host if request.client else None
    return await assume_support_grant(
        session=session,
        actor_identity_id=ctx.identity_id,
        grant_id=grant_id,
        ip_address=client_ip,
    )


@router.get("/platform/takeout.zip")
async def download_tenant_data_takeout(
    ctx: TenantContext = Depends(require_permission("billing.export")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    zip_bytes, filename = await export_tenant_data_takeout_zip(session, ctx)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
