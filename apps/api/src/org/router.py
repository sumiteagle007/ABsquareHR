"""Organization structure HTTP router (/api/v1/org/*)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.identity.dependencies import get_tenant_db, require_permission
from src.org.schemas import (
    BranchCreateRequest,
    BranchLocationUpdateRequest,
    BranchResponse,
    CostCenterCreateRequest,
    CostCenterResponse,
    DepartmentCreateRequest,
    DepartmentResponse,
    DesignationCreateRequest,
    DesignationResponse,
    GradeCreateRequest,
    GradeResponse,
    IdSeriesCreateRequest,
    IdSeriesResponse,
    LegalEntityCreateRequest,
    LegalEntityResponse,
    OrgSettingsToggles,
    OrgSettingsUpdateRequest,
    PayGroupCreateRequest,
    PayGroupResponse,
)
from src.org.service import (
    create_branch,
    create_cost_center,
    create_department,
    create_designation,
    create_grade,
    create_id_series,
    create_legal_entity,
    create_pay_group,
    delete_branch,
    delete_department,
    delete_designation,
    delete_pay_group,
    get_org_settings,
    list_branches,
    list_cost_centers,
    list_departments,
    list_designations,
    list_grades,
    list_id_series,
    list_legal_entities,
    list_pay_groups,
    update_branch_location,
    update_org_settings,
)

router = APIRouter(prefix="/org", tags=["Organization Structure"])


@router.get("/legal-entities", response_model=list[LegalEntityResponse])
async def get_legal_entities(
    ctx: TenantContext = Depends(require_permission("org.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[LegalEntityResponse]:
    return await list_legal_entities(session, ctx)


@router.post("/legal-entities", response_model=LegalEntityResponse, status_code=201)
async def post_legal_entity(
    payload: LegalEntityCreateRequest,
    ctx: TenantContext = Depends(require_permission("org.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> LegalEntityResponse:
    return await create_legal_entity(session, ctx, payload)


@router.get("/branches", response_model=list[BranchResponse])
async def get_branches(
    ctx: TenantContext = Depends(require_permission("org.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[BranchResponse]:
    return await list_branches(session, ctx)


@router.post("/branches", response_model=BranchResponse, status_code=201)
async def post_branch(
    payload: BranchCreateRequest,
    ctx: TenantContext = Depends(require_permission("org.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> BranchResponse:
    return await create_branch(session, ctx, payload)


@router.patch("/branches/{branch_id}/location", response_model=BranchResponse)
async def patch_branch_location(
    branch_id: uuid.UUID,
    payload: BranchLocationUpdateRequest,
    ctx: TenantContext = Depends(require_permission("org.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> BranchResponse:
    return await update_branch_location(session, ctx, branch_id, payload)


@router.delete("/branches/{branch_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_branch(
    branch_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("org.delete")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    await delete_branch(session, ctx, branch_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/departments", response_model=list[DepartmentResponse])
async def get_departments(
    ctx: TenantContext = Depends(require_permission("org.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[DepartmentResponse]:
    return await list_departments(session, ctx)


@router.post("/departments", response_model=DepartmentResponse, status_code=201)
async def post_department(
    payload: DepartmentCreateRequest,
    ctx: TenantContext = Depends(require_permission("org.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> DepartmentResponse:
    return await create_department(session, ctx, payload)


@router.delete("/departments/{dept_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_department(
    dept_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("org.delete")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    await delete_department(session, ctx, dept_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/designations", response_model=list[DesignationResponse])
async def get_designations(
    ctx: TenantContext = Depends(require_permission("org.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[DesignationResponse]:
    return await list_designations(session, ctx)


@router.post("/designations", response_model=DesignationResponse, status_code=201)
async def post_designation(
    payload: DesignationCreateRequest,
    ctx: TenantContext = Depends(require_permission("org.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> DesignationResponse:
    return await create_designation(session, ctx, payload)


@router.delete("/designations/{designation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_designation(
    designation_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("org.delete")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    await delete_designation(session, ctx, designation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/grades", response_model=list[GradeResponse])
async def get_grades(
    ctx: TenantContext = Depends(require_permission("org.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[GradeResponse]:
    return await list_grades(session, ctx)


@router.post("/grades", response_model=GradeResponse, status_code=201)
async def post_grade(
    payload: GradeCreateRequest,
    ctx: TenantContext = Depends(require_permission("org.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> GradeResponse:
    return await create_grade(session, ctx, payload)


@router.get("/cost-centers", response_model=list[CostCenterResponse])
async def get_cost_centers(
    ctx: TenantContext = Depends(require_permission("org.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[CostCenterResponse]:
    return await list_cost_centers(session, ctx)


@router.post("/cost-centers", response_model=CostCenterResponse, status_code=201)
async def post_cost_center(
    payload: CostCenterCreateRequest,
    ctx: TenantContext = Depends(require_permission("org.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> CostCenterResponse:
    return await create_cost_center(session, ctx, payload)


@router.get("/pay-groups", response_model=list[PayGroupResponse])
async def get_pay_groups(
    ctx: TenantContext = Depends(require_permission("org.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[PayGroupResponse]:
    return await list_pay_groups(session, ctx)


@router.post("/pay-groups", response_model=PayGroupResponse, status_code=201)
async def post_pay_group(
    payload: PayGroupCreateRequest,
    ctx: TenantContext = Depends(require_permission("org.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PayGroupResponse:
    return await create_pay_group(session, ctx, payload)


@router.delete("/pay-groups/{pay_group_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_pay_group(
    pay_group_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("org.delete")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    await delete_pay_group(session, ctx, pay_group_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/id-series", response_model=list[IdSeriesResponse])
async def get_id_series(
    ctx: TenantContext = Depends(require_permission("org.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[IdSeriesResponse]:
    return await list_id_series(session, ctx)


@router.post("/id-series", response_model=IdSeriesResponse, status_code=201)
async def post_id_series(
    payload: IdSeriesCreateRequest,
    ctx: TenantContext = Depends(require_permission("org.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> IdSeriesResponse:
    return await create_id_series(session, ctx, payload)


@router.get("/settings", response_model=OrgSettingsToggles)
async def get_settings(
    ctx: TenantContext = Depends(require_permission("org.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> OrgSettingsToggles:
    return await get_org_settings(session, ctx)


@router.patch("/settings", response_model=OrgSettingsToggles)
async def patch_settings(
    payload: OrgSettingsUpdateRequest,
    ctx: TenantContext = Depends(require_permission("org.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> OrgSettingsToggles:
    return await update_org_settings(session, ctx, payload)
