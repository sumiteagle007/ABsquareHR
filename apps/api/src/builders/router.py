"""FastAPI router for No-Code Custom Role, Workflow Simulator & Custom Field Builders."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.builders import service
from src.builders.schemas import (
    CustomFieldCreateRequest,
    CustomFieldResponse,
    CustomRoleCreateRequest,
    RoleSummaryResponse,
    WorkflowConfigResponse,
    WorkflowConfigUpsertRequest,
    WorkflowSimulateRequest,
    WorkflowSimulateResponse,
)
from src.core.database import TenantContext
from src.identity.dependencies import get_tenant_db, require_permission

router = APIRouter(prefix="/builders", tags=["No-Code Admin Builders (MVP 1B)"])


@router.get("/roles", response_model=list[RoleSummaryResponse])
async def get_roles(
    ctx: TenantContext = Depends(require_permission("roles.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[RoleSummaryResponse]:
    return await service.list_roles(session, ctx)


@router.post("/roles", response_model=RoleSummaryResponse, status_code=status.HTTP_201_CREATED)
async def create_role(
    payload: CustomRoleCreateRequest,
    ctx: TenantContext = Depends(require_permission("roles.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> RoleSummaryResponse:
    return await service.create_custom_role(session, ctx, payload)


@router.get("/workflows", response_model=list[WorkflowConfigResponse])
async def get_workflows(
    ctx: TenantContext = Depends(require_permission("workflows.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[WorkflowConfigResponse]:
    return await service.list_workflows(session, ctx)


@router.post("/workflows", response_model=WorkflowConfigResponse)
async def save_workflow(
    payload: WorkflowConfigUpsertRequest,
    ctx: TenantContext = Depends(require_permission("workflows.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> WorkflowConfigResponse:
    return await service.upsert_workflow_config(session, ctx, payload)


@router.post("/workflows/{workflow_id}/simulate", response_model=WorkflowSimulateResponse)
async def simulate_workflow(
    workflow_id: uuid.UUID,
    payload: WorkflowSimulateRequest,
    ctx: TenantContext = Depends(require_permission("workflows.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> WorkflowSimulateResponse:
    return await service.simulate_workflow_by_id(session, ctx, workflow_id, payload)


@router.get("/custom-fields", response_model=list[CustomFieldResponse])
async def get_custom_fields(
    entity_type: str | None = Query(default=None),
    ctx: TenantContext = Depends(require_permission("org.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[CustomFieldResponse]:
    return await service.list_custom_fields(session, ctx, entity_type=entity_type)


@router.post(
    "/custom-fields",
    response_model=CustomFieldResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_custom_field(
    payload: CustomFieldCreateRequest,
    ctx: TenantContext = Depends(require_permission("org.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> CustomFieldResponse:
    return await service.create_custom_field(session, ctx, payload)
