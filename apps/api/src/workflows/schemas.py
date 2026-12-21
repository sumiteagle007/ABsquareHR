"""Pydantic schemas for Unified Task Inbox and approval decisions."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class TaskInboxItem(BaseModel):
    task_id: str
    instance_id: uuid.UUID | None = None
    category: Literal["approval", "probation", "document_verification", "payroll_exception"]
    entity_type: str
    entity_id: uuid.UUID
    title: str
    subtitle: str
    priority: Literal["critical", "high", "medium"]
    due_at: datetime
    is_overdue: bool
    aging_label: str
    can_bulk_approve: bool


class TaskInboxResponse(BaseModel):
    items: list[TaskInboxItem]
    total: int
    overdue_count: int


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    remarks: str | None = Field(default=None, max_length=500)


class ApprovalDecisionResponse(BaseModel):
    instance_id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    status: str


class BulkApproveRequest(BaseModel):
    instance_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)
    remarks: str | None = Field(default=None, max_length=500)


class BulkApproveResponse(BaseModel):
    approved_count: int
    approved_ids: list[uuid.UUID]
