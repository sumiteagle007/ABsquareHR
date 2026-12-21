"""Pydantic schemas for Expense Categories, Claims, Approvals & Finance Verification."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class ExpenseCategoryCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=48)
    name: str = Field(..., min_length=2, max_length=120)
    max_per_claim: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    max_monthly: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    receipt_required_above: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    hard_block_over_limit: bool = False


class ExpenseCategoryResponse(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    max_per_claim: Decimal | None
    max_monthly: Decimal | None
    receipt_required_above: Decimal
    hard_block_over_limit: bool
    is_active: bool


class ExpenseLineCreateRequest(BaseModel):
    category_id: uuid.UUID
    expense_date: date
    amount: Decimal = Field(..., gt=Decimal("0.00"))
    description: str = Field(..., min_length=2, max_length=500)
    receipt_s3_key: str | None = None


class ExpenseClaimCreateRequest(BaseModel):
    items: list[ExpenseLineCreateRequest] = Field(..., min_length=1)
    remarks: str | None = Field(default=None, max_length=500)


class ExpenseLineResponse(BaseModel):
    id: uuid.UUID
    category_id: uuid.UUID
    expense_date: date
    amount: Decimal
    approved_amount: Decimal
    description: str
    receipt_s3_key: str | None
    is_duplicate_flagged: bool


class ExpenseClaimResponse(BaseModel):
    id: uuid.UUID
    claim_number: str
    employee_id: uuid.UUID
    emp_code: str
    emp_name: str
    total_amount: Decimal
    approved_amount: Decimal
    status: str
    payout_mode: str
    policy_warnings: list[str]
    remarks: str | None
    items: list[ExpenseLineResponse]
    created_at: datetime


class ExpenseManagerDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    remarks: str | None = Field(default=None, max_length=500)


class ExpenseFinanceVerifyRequest(BaseModel):
    decision: Literal["verify", "reject"]
    payout_mode: Literal["payroll", "off_cycle"] = "payroll"
    line_approved_amounts: dict[str, Decimal] | None = None
    remarks: str | None = Field(default=None, max_length=500)
