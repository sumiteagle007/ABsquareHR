"""FastAPI router for Expense & Reimbursement Management (MVP 1B)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.expenses import service
from src.expenses.schemas import (
    ExpenseCategoryCreateRequest,
    ExpenseCategoryResponse,
    ExpenseClaimCreateRequest,
    ExpenseClaimResponse,
    ExpenseFinanceVerifyRequest,
    ExpenseManagerDecisionRequest,
)
from src.identity.dependencies import get_tenant_db, require_permission

router = APIRouter(prefix="/expenses", tags=["Expense & Reimbursement (MVP 1B)"])


@router.get("/categories", response_model=list[ExpenseCategoryResponse])
async def get_expense_categories(
    ctx: TenantContext = Depends(require_permission("expense.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[ExpenseCategoryResponse]:
    return await service.list_categories(session, ctx)


@router.post(
    "/categories",
    response_model=ExpenseCategoryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_expense_category(
    payload: ExpenseCategoryCreateRequest,
    ctx: TenantContext = Depends(require_permission("org.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ExpenseCategoryResponse:
    return await service.create_category(session, ctx, payload)


@router.get("/claims", response_model=list[ExpenseClaimResponse])
async def get_expense_claims(
    ctx: TenantContext = Depends(require_permission("expense.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[ExpenseClaimResponse]:
    return await service.list_expense_claims(session, ctx)


@router.post(
    "/claims",
    response_model=ExpenseClaimResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_claim(
    payload: ExpenseClaimCreateRequest,
    ctx: TenantContext = Depends(require_permission("expense.create")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ExpenseClaimResponse:
    return await service.submit_expense_claim(session, ctx, payload)


@router.post("/claims/{claim_id}/manager-decision", response_model=ExpenseClaimResponse)
async def manager_decision(
    claim_id: uuid.UUID,
    payload: ExpenseManagerDecisionRequest,
    ctx: TenantContext = Depends(require_permission("expense.approve")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ExpenseClaimResponse:
    return await service.manager_decide_claim(session, ctx, claim_id, payload)


@router.post("/claims/{claim_id}/finance-verify", response_model=ExpenseClaimResponse)
async def finance_verify(
    claim_id: uuid.UUID,
    payload: ExpenseFinanceVerifyRequest,
    ctx: TenantContext = Depends(
        require_permission("expense.approve", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ExpenseClaimResponse:
    return await service.finance_verify_claim(session, ctx, claim_id, payload)
