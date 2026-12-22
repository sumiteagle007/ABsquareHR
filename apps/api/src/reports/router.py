"""FastAPI router for Role-Based Dashboards, Global Search, Standard Reports & Activity Log."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.identity.dependencies import get_current_context, get_tenant_db, require_permission
from src.reports import service
from src.reports.schemas import (
    ActivityLogEntryResponse,
    DashboardSummaryResponse,
    GlobalSearchResponse,
    ReportCatalogItem,
    ReportDataResponse,
)

router = APIRouter(prefix="/reports", tags=["Dashboards, Global Search & Reports"])


@router.get("/dashboard", response_model=DashboardSummaryResponse)
async def get_role_dashboard(
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> DashboardSummaryResponse:
    return await service.get_dashboard_summary(session, ctx)


@router.get("/search", response_model=GlobalSearchResponse)
async def search_global(
    q: str = Query(default="", max_length=100),
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> GlobalSearchResponse:
    return await service.global_search(session, ctx, q)


@router.get("/catalog", response_model=list[ReportCatalogItem])
async def get_report_catalog(
    ctx: TenantContext = Depends(require_permission("reports.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[ReportCatalogItem]:
    return await service.list_authorized_reports(session, ctx)


@router.get("/activity", response_model=list[ActivityLogEntryResponse])
async def get_activity_log(
    entity_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    ctx: TenantContext = Depends(require_permission("audit.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[ActivityLogEntryResponse]:
    return await service.list_activity_logs(session, ctx, entity_type=entity_type, limit=limit)


@router.get("/{report_code}", response_model=ReportDataResponse)
async def preview_report(
    report_code: str,
    branch_id: uuid.UUID | None = Query(default=None),
    dept_id: uuid.UUID | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    ctx: TenantContext = Depends(require_permission("reports.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ReportDataResponse:
    return await service.run_standard_report(
        session,
        ctx,
        report_code,
        branch_id=branch_id,
        dept_id=dept_id,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/{report_code}/export", response_class=PlainTextResponse)
async def export_report_csv(
    report_code: str,
    branch_id: uuid.UUID | None = Query(default=None),
    dept_id: uuid.UUID | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    ctx: TenantContext = Depends(require_permission("reports.export")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PlainTextResponse:
    csv_text = await service.export_standard_report_csv(
        session,
        ctx,
        report_code,
        branch_id=branch_id,
        dept_id=dept_id,
        date_from=date_from,
        date_to=date_to,
    )
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{report_code}.csv"'},
    )
