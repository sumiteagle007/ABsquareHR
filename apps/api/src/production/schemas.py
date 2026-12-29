"""Pydantic schemas for RCM catalogs, assignments, daily sheets, and dashboards."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

RcmPhase = Literal["FRONT_END", "MID_CYCLE", "BACK_END", "QA_SUPPORT"]
SowUom = Literal["Claims", "Charts", "Verifications", "Line Items", "Calls", "Accounts"]
AuxType = Literal["TRAINING", "DOWNTIME"]
AuxReason = Literal[
    "CLIENT_CALIBRATION",
    "NEW_SOW_ONBOARDING",
    "QA_FEEDBACK",
    "COMPLIANCE_TRAINING",
    "EHR_DOWN",
    "VPN_ISSUE",
    "SYSTEM_HARDWARE",
    "LOW_INVENTORY",
    "OTHER",
]


class RcmClientCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    specialty: str | None = Field(default=None, max_length=120)


class RcmClientResponse(BaseModel):
    id: uuid.UUID
    name: str
    specialty: str | None
    is_active: bool


class SowCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    rcm_phase: RcmPhase
    uom: SowUom


class SowResponse(BaseModel):
    id: uuid.UUID
    name: str
    rcm_phase: str
    uom: str
    is_active: bool


class SowTargetUpsert(BaseModel):
    sow_id: uuid.UUID
    rcm_client_id: uuid.UUID | None = None
    hourly_target: Decimal = Field(gt=0)
    effective_from: date
    reason: str | None = Field(default=None, max_length=500)


class SowTargetResponse(BaseModel):
    id: uuid.UUID
    sow_id: uuid.UUID
    rcm_client_id: uuid.UUID | None
    hourly_target: Decimal
    effective_from: date
    effective_to: date | None


class SowAssignmentCreate(BaseModel):
    employee_id: str = Field(min_length=1, max_length=64)
    sow_id: uuid.UUID
    rcm_client_id: uuid.UUID | None = None
    is_primary: bool = False
    effective_from: date
    effective_to: date | None = None


class SowAssignmentResponse(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    sow_id: uuid.UUID
    sow_name: str
    rcm_client_id: uuid.UUID | None
    is_primary: bool
    effective_from: date
    effective_to: date | None
    hourly_target: Decimal | None = None
    uom: str | None = None


class ProductionItemInput(BaseModel):
    sow_id: uuid.UUID
    rcm_client_id: uuid.UUID | None = None
    submitted_qty: Decimal = Field(ge=0)


class AuxLogInput(BaseModel):
    aux_type: AuxType
    reason_code: AuxReason
    minutes: int = Field(gt=0, le=720)
    start_time: datetime | None = None
    end_time: datetime | None = None
    ticket_ref: str | None = Field(default=None, max_length=80)


class ProductionSheetSave(BaseModel):
    work_date: date | None = None
    items: list[ProductionItemInput] = Field(default_factory=list)
    aux_logs: list[AuxLogInput] = Field(default_factory=list)
    remarks: str | None = Field(default=None, max_length=1000)
    submit: bool = False


class ProductionItemResponse(BaseModel):
    id: uuid.UUID
    sow_id: uuid.UUID
    sow_name: str
    rcm_client_id: uuid.UUID | None
    target_snapshot: Decimal
    submitted_qty: Decimal
    rejected_qty: Decimal
    approved_qty: Decimal | None
    earned_mins: Decimal
    uom: str


class AuxLogResponse(BaseModel):
    id: uuid.UUID
    aux_type: str
    reason_code: str
    minutes: int
    start_time: datetime | None
    end_time: datetime | None
    ticket_ref: str | None
    status: str


class ProductionSheetResponse(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    employee_name: str | None = None
    work_date: date
    shift_id: uuid.UUID | None
    shift_name: str | None = None
    worked_mins: int
    break_mins: int
    training_mins: int
    downtime_mins: int
    net_productive_mins: int
    total_earned_mins: Decimal
    expected_net_mins: int
    raw_efficiency_pct: Decimal | None
    adjusted_efficiency_pct: Decimal | None
    utilization_pct: Decimal | None
    is_provisional: bool
    unassigned_shift: bool
    remarks: str | None
    status: str
    is_payroll_locked: bool
    day_tag: str
    remarks_required: bool
    items: list[ProductionItemResponse]
    aux_logs: list[AuxLogResponse]
    assigned_sows: list[SowAssignmentResponse] = Field(default_factory=list)


class ProductionApproveItem(BaseModel):
    item_id: uuid.UUID
    rejected_qty: Decimal = Field(ge=0)


class ProductionApproveAux(BaseModel):
    aux_id: uuid.UUID
    approved: bool


class ProductionDecisionRequest(BaseModel):
    approved: bool
    items: list[ProductionApproveItem] = Field(default_factory=list)
    aux_logs: list[ProductionApproveAux] = Field(default_factory=list)
    remarks: str | None = Field(default=None, max_length=500)


class TeamDashboardRow(BaseModel):
    sheet_id: uuid.UUID
    employee_id: uuid.UUID
    employee_name: str
    work_date: date
    status: str
    is_provisional: bool
    net_productive_mins: int
    adjusted_efficiency_pct: Decimal | None
    utilization_pct: Decimal | None
    day_tag: str
    unassigned_shift: bool


class TeamDashboardResponse(BaseModel):
    work_date: date
    rows: list[TeamDashboardRow]
    team_adjusted_efficiency_pct: Decimal | None
    team_utilization_pct: Decimal | None


class SowAuditResponse(BaseModel):
    id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    action: str
    old_value: dict[str, object] | None
    new_value: dict[str, object] | None
    reason: str | None
    created_at: datetime
