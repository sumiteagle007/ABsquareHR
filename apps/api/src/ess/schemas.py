"""Pydantic schemas for ESS Profile Updates, My Requests, Directory, Policies & HR Queries."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class TargetScopeSchema(BaseModel):
    scope: Literal["all", "entity", "branch", "dept"] = "all"
    ids: list[str] = Field(default_factory=list)


class InstantProfileUpdateRequest(BaseModel):
    phone: str | None = Field(default=None, max_length=32)
    emergency_contact_name: str | None = Field(default=None, max_length=150)
    emergency_contact_relation: str | None = Field(default=None, max_length=64)
    emergency_contact_phone: str | None = Field(default=None, max_length=32)


class ProfileChangeCreateRequest(BaseModel):
    field_group: Literal["legal_name", "bank_account", "pan", "statutory_ids"]
    proposed_values: dict[str, str]
    supporting_doc_s3_key: str | None = None


class ProfileChangeReviewRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    remarks: str | None = Field(default=None, max_length=500)


class ProfileChangeResponse(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    emp_code: str
    emp_name: str
    field_group: str
    proposed_values: dict[str, Any]
    supporting_doc_s3_key: str | None
    status: str
    remarks: str | None
    created_at: datetime
    reviewed_at: datetime | None


class MyRequestTimelineItem(BaseModel):
    request_id: uuid.UUID
    category: Literal["leave", "attendance_regularization", "profile_change", "exit"]
    title: str
    subtitle: str
    status: str
    submitted_at: datetime


class DirectoryMemberResponse(BaseModel):
    id: uuid.UUID
    emp_code: str
    full_name: str
    work_email: str
    branch_name: str
    dept_name: str
    designation_name: str
    manager_id: uuid.UUID | None
    status: str


class AnnouncementCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    content: str = Field(..., min_length=3)
    target_scope: TargetScopeSchema = Field(default_factory=TargetScopeSchema)
    is_pinned: bool = False
    expires_at: datetime | None = None


class AnnouncementResponse(BaseModel):
    id: uuid.UUID
    title: str
    content: str
    target_scope: dict[str, Any]
    is_pinned: bool
    published_at: datetime
    expires_at: datetime | None


class PolicyCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    category: str = Field(default="hr_policy", max_length=64)
    version_label: str = Field(default="v1.0", max_length=32)
    content_or_s3_key: str = Field(..., min_length=3)
    target_scope: TargetScopeSchema = Field(default_factory=TargetScopeSchema)
    requires_ack: bool = True


class PolicyResponse(BaseModel):
    id: uuid.UUID
    title: str
    category: str
    version_label: str
    content_or_s3_key: str
    target_scope: dict[str, Any]
    requires_ack: bool
    acknowledged: bool
    acknowledged_at: datetime | None


class PolicyAckComplianceResponse(BaseModel):
    policy_id: uuid.UUID
    title: str
    total_eligible: int
    acknowledged_count: int
    pending_count: int
    acknowledged_employees: list[dict[str, Any]]


class HrQueryCreateRequest(BaseModel):
    category: Literal["payroll", "leave", "attendance", "policy", "documents", "general"]
    subject: str = Field(..., min_length=3, max_length=200)
    message: str = Field(..., min_length=3, max_length=2000)


class HrQueryReplyRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)


class HrQueryStatusUpdateRequest(BaseModel):
    status: Literal["open", "in_progress", "resolved"]


class DpdpConsentCreateRequest(BaseModel):
    consent_scope: Literal["selfie", "kyc"]
    notice_version: str | None = Field(default=None, max_length=32)


class DpdpConsentResponse(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    notice_version: str
    consent_scope: str
    accepted_at: datetime


class HrQueryResponse(BaseModel):
    id: uuid.UUID
    ticket_no: str
    employee_id: uuid.UUID
    emp_code: str
    emp_name: str
    category: str
    subject: str
    status: str
    messages: list[dict[str, Any]]
    created_at: datetime
    resolved_at: datetime | None
