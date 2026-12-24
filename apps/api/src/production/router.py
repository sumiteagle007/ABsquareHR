"""RCM production HTTP router (/api/v1/production/*)."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.identity.dependencies import get_tenant_db, require_permission
from src.production.schemas import (
    ProductionDecisionRequest,
    ProductionSheetResponse,
    ProductionSheetSave,
    RcmClientCreate,
    RcmClientResponse,
    SowAssignmentCreate,
    SowAssignmentResponse,
    SowAuditResponse,
    SowCreate,
    SowResponse,
    SowTargetResponse,
    SowTargetUpsert,
    TeamDashboardResponse,
)
from src.production.service import (
    archive_sow,
    assign_sow,
    create_client,
    create_sow,
    decide_sheet,
    get_or_create_sheet,
    list_assignments,
    list_audit,
    list_clients,
    list_sows,
    list_targets,
    save_sheet,
    team_dashboard,
    upsert_target,
)

router = APIRouter(prefix="/production", tags=["RCM Production"])


@router.get("/clients", response_model=list[RcmClientResponse])
async def get_clients(
    ctx: TenantContext = Depends(require_permission("production.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[RcmClientResponse]:
    return await list_clients(session, ctx)


@router.post("/clients", response_model=RcmClientResponse, status_code=201)
async def post_client(
    payload: RcmClientCreate,
    ctx: TenantContext = Depends(require_permission("production.catalog.global")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> RcmClientResponse:
    return await create_client(session, ctx, payload)


@router.get("/sows", response_model=list[SowResponse])
async def get_sows(
    q: str | None = Query(default=None),
    ctx: TenantContext = Depends(require_permission("production.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[SowResponse]:
    return await list_sows(session, ctx, q)


@router.post("/sows", response_model=SowResponse, status_code=201)
async def post_sow(
    payload: SowCreate,
    ctx: TenantContext = Depends(require_permission("production.catalog")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> SowResponse:
    return await create_sow(session, ctx, payload)


@router.post("/sows/{sow_id}/archive", response_model=SowResponse)
async def post_archive_sow(
    sow_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("production.catalog.global")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> SowResponse:
    return await archive_sow(session, ctx, sow_id)


@router.get("/targets", response_model=list[SowTargetResponse])
async def get_targets(
    sow_id: uuid.UUID | None = Query(default=None),
    ctx: TenantContext = Depends(require_permission("production.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[SowTargetResponse]:
    return await list_targets(session, ctx, sow_id)


@router.post("/targets", response_model=SowTargetResponse, status_code=201)
async def post_target(
    payload: SowTargetUpsert,
    ctx: TenantContext = Depends(require_permission("production.catalog")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> SowTargetResponse:
    return await upsert_target(session, ctx, payload)


@router.post("/assignments", response_model=SowAssignmentResponse, status_code=201)
async def post_assignment(
    payload: SowAssignmentCreate,
    ctx: TenantContext = Depends(require_permission("production.assign")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> SowAssignmentResponse:
    return await assign_sow(session, ctx, payload)


@router.get("/assignments", response_model=list[SowAssignmentResponse])
async def get_assignments(
    employee_id: uuid.UUID,
    work_date: date,
    ctx: TenantContext = Depends(require_permission("production.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[SowAssignmentResponse]:
    return await list_assignments(session, ctx, employee_id, work_date)


@router.get("/sheets/today", response_model=ProductionSheetResponse)
async def get_today_sheet(
    employee_id: uuid.UUID | None = Query(default=None),
    work_date: date | None = Query(default=None),
    ctx: TenantContext = Depends(require_permission("production.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ProductionSheetResponse:
    return await get_or_create_sheet(session, ctx, employee_id=employee_id, work_date=work_date)


@router.put("/sheets/today", response_model=ProductionSheetResponse)
async def put_today_sheet(
    payload: ProductionSheetSave,
    ctx: TenantContext = Depends(require_permission("production.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ProductionSheetResponse:
    return await save_sheet(session, ctx, payload)


@router.post("/sheets/{sheet_id}/decision", response_model=ProductionSheetResponse)
async def post_sheet_decision(
    sheet_id: uuid.UUID,
    payload: ProductionDecisionRequest,
    ctx: TenantContext = Depends(require_permission("production.approve")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ProductionSheetResponse:
    return await decide_sheet(session, ctx, sheet_id, payload)


@router.get("/dashboard", response_model=TeamDashboardResponse)
async def get_dashboard(
    work_date: date | None = Query(default=None),
    ctx: TenantContext = Depends(require_permission("production.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> TeamDashboardResponse:
    return await team_dashboard(session, ctx, work_date)


@router.get("/audit", response_model=list[SowAuditResponse])
async def get_audit(
    ctx: TenantContext = Depends(require_permission("production.audit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[SowAuditResponse]:
    return await list_audit(session, ctx)
