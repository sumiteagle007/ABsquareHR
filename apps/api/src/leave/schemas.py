"""Pydantic v2 schemas for Leave Types, Balances, Ledger, Previews, Requests & Adjustments."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field


class LeaveTypeCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    is_paid: bool = True
    annual_entitlement: Decimal = Field(default=Decimal("0.00"), ge=0)
    accrual_mode: Literal["upfront", "monthly_pro_rata", "quarterly", "none"] = "monthly_pro_rata"
    eligibility_jsonb: dict[str, Any] = Field(default_factory=dict)
    sandwich_enabled: bool = False
    carry_forward_cap: Decimal = Field(default=Decimal("0.00"), ge=0)
    encashable: bool = False
    requires_attachment_after_days: Decimal | None = Field(default=None, ge=0)
    comp_off_expiry_days: int | None = Field(default=None, ge=1, le=365)


class LeaveTypeResponse(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    is_paid: bool
    annual_entitlement: Decimal
    accrual_mode: str
    sandwich_enabled: bool
    carry_forward_cap: Decimal
    encashable: bool
    requires_attachment_after_days: Decimal | None


class LeaveBalanceResponse(BaseModel):
    leave_type_id: uuid.UUID
    leave_code: str
    leave_name: str
    leave_year: int
    opening: Decimal
    accrued: Decimal
    used: Decimal
    pending: Decimal
    encashed: Decimal
    lapsed: Decimal
    available: Decimal


class LeaveLedgerEntryResponse(BaseModel):
    id: uuid.UUID
    entry_type: str
    delta_days: Decimal
    reason: str
    ref_id: uuid.UUID | None
    created_at: datetime


LeaveSession = Literal["FULL", "FIRST_HALF", "SECOND_HALF"]


class LeavePreviewRequest(BaseModel):
    leave_type_id: uuid.UUID
    start_date: date
    end_date: date
    is_half_day: bool = False
    start_session: LeaveSession = "FULL"
    end_session: LeaveSession = "FULL"


class LeavePreviewResponse(BaseModel):
    chargeable_days: Decimal
    sandwich_days: Decimal
    month_split: dict[str, Decimal]
    attachment_required: bool
    available_balance: Decimal
    sufficient_balance: bool


class LeaveRequestCreate(BaseModel):
    leave_type_id: uuid.UUID
    start_date: date
    end_date: date
    is_half_day: bool = False
    start_session: LeaveSession = "FULL"
    end_session: LeaveSession = "FULL"
    attachment_s3_key: str | None = None
    reason: str = Field(min_length=3, max_length=500)
    address_during_leave: str | None = Field(default=None, max_length=300)
    contact_number: str | None = Field(default=None, max_length=32)


class LeaveRequestResponse(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    leave_type_id: uuid.UUID
    start_date: date
    end_date: date
    is_half_day: bool
    start_session: str = "FULL"
    end_session: str = "FULL"
    chargeable_days: Decimal
    sandwich_days: Decimal
    month_split: dict[str, str]
    status: str
    reason: str
    address_during_leave: str | None = None
    contact_number: str | None = None


class LeaveAdjustmentRequest(BaseModel):
    employee_id: uuid.UUID
    leave_type_id: uuid.UUID
    leave_year: int
    delta_days: Decimal = Field(ge=Decimal("-30"), le=Decimal("30"))
    reason: str = Field(min_length=5, max_length=500)
