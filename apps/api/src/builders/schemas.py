"""Pydantic schemas for Custom Roles, Conditional Workflows & Custom Fields Builders."""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field


class CustomRoleCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=100)
    requires_mfa: bool = False
    permissions: list[str] = Field(..., min_length=1)
    sensitive_flags: list[str] = Field(default_factory=list)


class RoleSummaryResponse(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    is_system_template: bool
    requires_mfa: bool
    permissions: list[str]
    sensitive_flags: list[str]


class WorkflowStepInput(BaseModel):
    approver_role: str = Field(..., min_length=2, max_length=64)
    sla_hours: int = Field(default=48, ge=1, le=720)
    condition: dict[str, Any] | None = None


class WorkflowConfigUpsertRequest(BaseModel):
    module: Literal["leave", "attendance_regularization", "expense", "profile_change", "exit", "payroll"]
    conditions_jsonb: dict[str, Any] = Field(default_factory=dict)
    steps: list[WorkflowStepInput] = Field(..., min_length=1, max_length=5)
    sla_escalation_hours: int = Field(default=48, ge=1, le=720)
    delegation_rules_jsonb: dict[str, Any] = Field(default_factory=dict)


class WorkflowConfigResponse(BaseModel):
    id: uuid.UUID
    module: str
    workflow_version: int
    conditions_jsonb: dict[str, Any]
    steps: list[dict[str, Any]]
    sla_escalation_hours: int
    delegation_rules_jsonb: dict[str, Any]
    is_active: bool


class WorkflowSimulateRequest(BaseModel):
    sample_context: dict[str, Any] = Field(default_factory=dict)


class WorkflowSimulateStepResponse(BaseModel):
    step_no: int
    approver_role: str
    resolved_role_after_ooo: str
    triggered: bool
    reason: str
    sla_hours: int


class WorkflowSimulateResponse(BaseModel):
    workflow_id: uuid.UUID
    workflow_version: int
    workflow_matched: bool
    active_steps: list[WorkflowSimulateStepResponse]
    skipped_steps: list[WorkflowSimulateStepResponse]


class CustomFieldCreateRequest(BaseModel):
    entity_type: Literal["employee", "branch", "expense"]
    field_key: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    label: str = Field(..., min_length=2, max_length=120)
    field_type: Literal["text", "number", "date", "dropdown"]
    options: list[str] = Field(default_factory=list)
    is_required: bool = False


class CustomFieldResponse(BaseModel):
    id: uuid.UUID
    entity_type: str
    field_key: str
    label: str
    field_type: str
    options: list[str]
    is_required: bool
    is_active: bool
