"""FastAPI router for Exit Management & F&F Settlement."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.core.redis import AuthVersionStore, get_auth_store
from src.exits import service
from src.exits.schemas import EssResignationCreateRequest, ExitCreateRequest, ExitResponse
from src.identity.dependencies import get_tenant_db, require_any_permission, require_permission

router = APIRouter(prefix="/exits", tags=["Exit Management & F&F"])


@router.get("", response_model=list[ExitResponse])
async def get_exits(
    ctx: TenantContext = Depends(require_any_permission("exit.view", "exit.self.resign")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[ExitResponse]:
    return await service.list_exit_requests(session, ctx)


@router.post("", response_model=ExitResponse, status_code=status.HTTP_201_CREATED)
async def initiate_exit(
    payload: ExitCreateRequest,
    ctx: TenantContext = Depends(require_permission("exit.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ExitResponse:
    return await service.create_exit_request(session, ctx, payload)


@router.post("/{exit_id}/compute-fnf", response_model=ExitResponse)
async def compute_fnf_settlement(
    exit_id: uuid.UUID,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.edit", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ExitResponse:
    return await service.compute_exit_fnf(session, ctx, exit_id)


@router.post("/{exit_id}/complete", response_model=ExitResponse)
async def complete_exit(
    exit_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("exit.approve")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> ExitResponse:
    return await service.complete_exit_and_revoke_access(session, ctx, exit_id, auth_store)


@router.post("/my/resign", response_model=ExitResponse, status_code=status.HTTP_201_CREATED)
async def submit_ess_resignation(
    payload: EssResignationCreateRequest,
    ctx: TenantContext = Depends(require_any_permission("exit.self.resign", "exit.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ExitResponse:
    return await service.submit_my_resignation(session, ctx, payload)


@router.post("/{exit_id}/withdraw", response_model=ExitResponse)
async def withdraw_resignation(
    exit_id: uuid.UUID,
    ctx: TenantContext = Depends(
        require_any_permission("exit.self.resign", "exit.approve", "exit.create")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ExitResponse:
    return await service.withdraw_exit_request(session, ctx, exit_id)


@router.get("/{exit_id}/letters/{letter_type}")
async def download_exit_letter(
    exit_id: uuid.UUID,
    letter_type: str,
    ctx: TenantContext = Depends(require_any_permission("exit.view", "exit.self.resign")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    pdf_bytes = await service.generate_exit_letter_pdf(
        session, ctx, exit_id=exit_id, letter_type=letter_type
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{letter_type}_{exit_id}.pdf"'
        },
    )
