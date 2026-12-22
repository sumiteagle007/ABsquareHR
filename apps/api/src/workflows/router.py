"""Unified Task & Action Inbox HTTP endpoints (/api/v1/inbox/*)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.identity.dependencies import get_current_context, get_tenant_db
from src.workflows.schemas import (
    ApprovalDecisionRequest,
    ApprovalDecisionResponse,
    BulkApproveRequest,
    BulkApproveResponse,
    TaskInboxResponse,
)
from src.workflows.service import (
    act_on_approval_instance,
    bulk_approve_instances,
    list_unified_inbox,
)

router = APIRouter(prefix="/inbox", tags=["Unified Task Inbox & Approvals"])


@router.get("", response_model=TaskInboxResponse)
async def get_inbox(
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> TaskInboxResponse:
    return await list_unified_inbox(session, ctx)


@router.post("/{instance_id}/decision", response_model=ApprovalDecisionResponse)
async def decide_approval(
    instance_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ApprovalDecisionResponse:
    return await act_on_approval_instance(
        session=session,
        ctx=ctx,
        instance_id=instance_id,
        payload=payload,
    )


@router.post("/bulk-approve", response_model=BulkApproveResponse)
async def bulk_approve(
    payload: BulkApproveRequest,
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> BulkApproveResponse:
    return await bulk_approve_instances(session=session, ctx=ctx, payload=payload)
