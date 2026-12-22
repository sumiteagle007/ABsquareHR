"""Leave management HTTP router (/api/v1/leave/*)."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.identity.dependencies import get_tenant_db, require_permission
from src.leave.schemas import (
    LeaveAdjustmentRequest,
    LeaveBalanceResponse,
    LeaveLedgerEntryResponse,
    LeavePreviewRequest,
    LeavePreviewResponse,
    LeaveRequestCreate,
    LeaveRequestResponse,
    LeaveTypeCreateRequest,
    LeaveTypeResponse,
)
from src.leave.service import (
    adjust_leave_balance,
    cancel_leave_request,
    create_leave_type,
    get_employee_balances,
    get_ledger_history,
    list_leave_types,
    list_my_leave_requests,
    preview_leave_request,
    seed_india_leave_defaults,
    submit_leave_request,
)

router = APIRouter(prefix="/leave", tags=["Leave Management"])


@router.get("/types", response_model=list[LeaveTypeResponse])
async def get_types(
    ctx: TenantContext = Depends(require_permission("leave.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[LeaveTypeResponse]:
    return await list_leave_types(session, ctx)


@router.post("/types", response_model=LeaveTypeResponse, status_code=201)
async def post_type(
    payload: LeaveTypeCreateRequest,
    ctx: TenantContext = Depends(require_permission("leave.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> LeaveTypeResponse:
    return await create_leave_type(session, ctx, payload)


@router.post("/types/seed-india-defaults", response_model=list[LeaveTypeResponse], status_code=201)
async def post_seed_defaults(
    ctx: TenantContext = Depends(require_permission("leave.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[LeaveTypeResponse]:
    return await seed_india_leave_defaults(session, ctx)


@router.get("/balances", response_model=list[LeaveBalanceResponse])
async def get_balances(
    year: int = Query(default_factory=lambda: date.today().year),
    ctx: TenantContext = Depends(require_permission("leave.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[LeaveBalanceResponse]:
    return await get_employee_balances(session, ctx, year)


@router.get("/ledger/{leave_type_id}", response_model=list[LeaveLedgerEntryResponse])
async def get_ledger(
    leave_type_id: uuid.UUID,
    year: int = Query(default_factory=lambda: date.today().year),
    ctx: TenantContext = Depends(require_permission("leave.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[LeaveLedgerEntryResponse]:
    return await get_ledger_history(session, ctx, leave_type_id, year)


@router.post("/preview", response_model=LeavePreviewResponse)
async def post_preview(
    payload: LeavePreviewRequest,
    ctx: TenantContext = Depends(require_permission("leave.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> LeavePreviewResponse:
    return await preview_leave_request(session, ctx, payload)


@router.get("/requests", response_model=list[LeaveRequestResponse])
async def get_requests(
    ctx: TenantContext = Depends(require_permission("leave.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[LeaveRequestResponse]:
    return await list_my_leave_requests(session, ctx)


@router.post("/requests", response_model=LeaveRequestResponse, status_code=201)
async def post_request(
    payload: LeaveRequestCreate,
    ctx: TenantContext = Depends(require_permission("leave.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> LeaveRequestResponse:
    return await submit_leave_request(session, ctx, payload)


@router.post("/requests/{request_id}/cancel", response_model=LeaveRequestResponse)
async def post_cancel(
    request_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("leave.delete")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> LeaveRequestResponse:
    return await cancel_leave_request(session=session, ctx=ctx, request_id=request_id)


@router.post("/adjustments", response_model=LeaveBalanceResponse)
async def post_adjustment(
    payload: LeaveAdjustmentRequest,
    ctx: TenantContext = Depends(require_permission("leave.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> LeaveBalanceResponse:
    return await adjust_leave_balance(session=session, ctx=ctx, payload=payload)
