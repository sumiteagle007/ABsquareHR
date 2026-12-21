"""Pydantic schemas for HR Separation & Full & Final (F&F) Exit Management."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field


class ExitCreateRequest(BaseModel):
    employee_id: uuid.UUID
    separation_type: Literal["resignation", "termination", "contract_end", "absconding", "retirement"]
    resignation_date: date
    notice_period_days: int = Field(default=30, ge=0, le=180)
    approved_lwd: date | None = None
    notice_buyout_days: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    notice_shortfall_days: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    encashable_leave_days: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    reason: str | None = Field(default=None, max_length=1000)


class EssResignationCreateRequest(BaseModel):
    resignation_date: date
    notice_period_days: int = Field(default=30, ge=0, le=180)
    requested_lwd: date | None = None
    notice_buyout_days: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    reason: str = Field(..., min_length=5, max_length=1000)


class ExitResponse(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    emp_code: str
    emp_name: str
    separation_type: str
    initiated_by_role: str
    resignation_date: date
    notice_period_days: int
    calculated_lwd: date
    approved_lwd: date | None
    notice_buyout_days: Decimal
    notice_shortfall_days: Decimal
    encashable_leave_days: Decimal
    reason: str | None
    status: str
    fnf_summary: dict[str, Any]
    access_revoked_at: datetime | None
    created_at: datetime
