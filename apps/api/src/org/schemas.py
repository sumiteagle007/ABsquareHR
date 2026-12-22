"""Pydantic v2 schemas for Organization Structure, Pay Groups, ID Series, and Org Settings."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class LegalEntityCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    pan: str | None = Field(default=None, max_length=20)
    tan: str | None = Field(default=None, max_length=20)
    pf_est_code: str | None = Field(default=None, max_length=50)
    esi_code: str | None = Field(default=None, max_length=50)


class LegalEntityResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    is_default: bool
    pan: str | None
    tan: str | None
    pf_est_code: str | None
    esi_code: str | None


class BranchCreateRequest(BaseModel):
    legal_entity_id: uuid.UUID | None = None
    name: str = Field(min_length=2, max_length=200)
    state_code: str = Field(min_length=2, max_length=16)
    country_code: str = Field(default="IN", min_length=2, max_length=8)
    timezone: str = Field(default="Asia/Kolkata", max_length=64)
    lat: Decimal = Field(ge=Decimal("-90"), le=Decimal("90"))
    lng: Decimal = Field(ge=Decimal("-180"), le=Decimal("180"))
    geofence_radius_m: int = Field(default=100, ge=10, le=50000)
    allowed_ips: list[str] = Field(default_factory=list)


class BranchLocationUpdateRequest(BaseModel):
    lat: Decimal = Field(ge=Decimal("-90"), le=Decimal("90"))
    lng: Decimal = Field(ge=Decimal("-180"), le=Decimal("180"))
    geofence_radius_m: int = Field(default=100, ge=10, le=50000)


class BranchResponse(BaseModel):
    id: uuid.UUID
    legal_entity_id: uuid.UUID
    name: str
    state_code: str
    country_code: str
    timezone: str
    lat: Decimal | None
    lng: Decimal | None
    geofence_radius_m: int | None
    allowed_ips: list[str]


class DepartmentCreateRequest(BaseModel):
    legal_entity_id: uuid.UUID | None = None
    parent_dept_id: uuid.UUID | None = None
    name: str = Field(min_length=2, max_length=150)
    code: str = Field(min_length=1, max_length=50)


class DepartmentResponse(BaseModel):
    id: uuid.UUID
    legal_entity_id: uuid.UUID
    parent_dept_id: uuid.UUID | None
    name: str
    code: str
    head_employee_id: uuid.UUID | None


class DesignationCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    code: str = Field(min_length=1, max_length=50)
    grade_id: uuid.UUID | None = None


class DesignationResponse(BaseModel):
    id: uuid.UUID
    name: str
    code: str
    grade_id: uuid.UUID | None


class GradeCreateRequest(BaseModel):
    legal_entity_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=120)
    code: str = Field(min_length=1, max_length=50)
    level_order: int = Field(default=1, ge=1, le=100)


class GradeResponse(BaseModel):
    id: uuid.UUID
    legal_entity_id: uuid.UUID
    name: str
    code: str
    level_order: int


class CostCenterCreateRequest(BaseModel):
    legal_entity_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=150)
    code: str = Field(min_length=1, max_length=50)


class CostCenterResponse(BaseModel):
    id: uuid.UUID
    legal_entity_id: uuid.UUID
    name: str
    code: str


class PayGroupCreateRequest(BaseModel):
    legal_entity_id: uuid.UUID | None = None
    name: str = Field(min_length=2, max_length=150)
    pay_day_of_month: int = Field(default=1, ge=1, le=31)
    attendance_cutoff_start_day: int = Field(default=1, ge=1, le=31)
    attendance_cutoff_end_day: int = Field(default=31, ge=1, le=31)
    day_calc_basis: Literal["calendar_days", "fixed_30", "working_days"] = "calendar_days"


class PayGroupResponse(BaseModel):
    id: uuid.UUID
    legal_entity_id: uuid.UUID
    name: str
    pay_day_of_month: int
    attendance_cutoff_start_day: int
    attendance_cutoff_end_day: int
    day_calc_basis: str


class IdSeriesCreateRequest(BaseModel):
    legal_entity_id: uuid.UUID | None = None
    employment_type: Literal["full_time", "part_time", "contract", "intern", "consultant"] = "full_time"
    prefix: str = Field(min_length=1, max_length=20)
    next_number: int = Field(default=1, ge=1)
    padding_width: int = Field(default=4, ge=2, le=8)


class IdSeriesResponse(BaseModel):
    id: uuid.UUID
    legal_entity_id: uuid.UUID
    employment_type: str
    prefix: str
    next_number: int
    padding_width: int


class OrgSettingsToggles(BaseModel):
    multi_entity_enabled: bool = False
    enable_grades: bool = False
    enable_cost_centers: bool = False
    enable_dotted_manager: bool = False
    enable_employee_categories: bool = False


class OrgSettingsUpdateRequest(BaseModel):
    enable_grades: bool | None = None
    enable_cost_centers: bool | None = None
    enable_dotted_manager: bool | None = None
    enable_employee_categories: bool | None = None
