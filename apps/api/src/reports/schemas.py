"""Pydantic schemas for Role-Based Dashboards, Global Search, Standard Reports & Activity Log."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel


class DashboardSummaryResponse(BaseModel):
    total_headcount: int
    active_count: int
    probation_count: int
    notice_count: int
    present_today: int
    on_leave_today: int
    missing_punches_today: int
    pending_inbox_count: int
    unread_notifications_count: int
    upcoming_probations_30d: int
    expiring_docs_30d: int
    open_hr_queries: int
    latest_payroll_period: str | None = None
    latest_payroll_status: str | None = None
    latest_payroll_net: Decimal | None = None


class GlobalSearchHit(BaseModel):
    kind: Literal["employee", "policy", "announcement", "report"]
    id: str
    title: str
    subtitle: str
    href: str


class GlobalSearchResponse(BaseModel):
    query: str
    hits: list[GlobalSearchHit]


class ReportCatalogItem(BaseModel):
    code: str
    name: str
    category: Literal["workforce", "attendance", "leave", "payroll", "exit"]
    description: str
    requires_payroll_access: bool


class ReportDataResponse(BaseModel):
    code: str
    name: str
    columns: list[str]
    rows: list[dict[str, Any]]
    total_rows: int
    generated_at: datetime


class ActivityLogEntryResponse(BaseModel):
    id: uuid.UUID
    action: str
    entity_type: str
    entity_id: uuid.UUID | None
    actor_identity_id: uuid.UUID | None
    after_jsonb: dict[str, Any] | None
    created_at: datetime
