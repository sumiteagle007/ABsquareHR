"""Pydantic v2 schemas for AI HR Co-Pilot & Conversational Analytics (ST-806, zero raw SQL)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

AllowedReportCodeLiteral = Literal[
    "headcount_workforce",
    "new_joiners",
    "probation_doc_expiry",
    "attendance_register",
    "leave_utilization",
    "payroll_cost_register",
    "statutory_summary",
    "exit_attrition",
]


class PolicyCitationItem(BaseModel):
    policy_id: uuid.UUID
    title: str
    version_label: str
    category: str
    excerpt: str


class AiDataPreviewRow(BaseModel):
    label: str
    detail: str
    badge: str | None = None
    href: str | None = None


class AiDraftSummary(BaseModel):
    draft_id: uuid.UUID
    draft_type: str
    title: str
    body: str
    status: str
    requires_human_confirmation: bool = True


class AiAskRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=2000)
    conversation_id: uuid.UUID | None = None
    context_module: str = Field(default="general", max_length=48)


class AiAskResponse(BaseModel):
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    intent_code: str
    guardrail_status: Literal[
        "allowed", "blocked_injection", "blocked_high_impact", "blocked_rbac"
    ]
    redacted_prompt: str
    answer_markdown: str
    citations: list[PolicyCitationItem] = Field(default_factory=list)
    data_rows: list[AiDataPreviewRow] = Field(default_factory=list)
    draft_proposal: AiDraftSummary | None = None
    suggested_followups: list[str] = Field(default_factory=list)
    created_at: datetime


class AiConversationItem(BaseModel):
    id: uuid.UUID
    title: str
    context_module: str
    updated_at: datetime


class AiMessageItem(BaseModel):
    id: uuid.UUID
    role: str
    intent_code: str
    guardrail_status: str
    redacted_content: str
    structured_payload: dict[str, Any]
    created_at: datetime


class AiDraftDecisionRequest(BaseModel):
    action: Literal["confirm_publish", "discard"]
    edited_title: str | None = Field(default=None, min_length=3, max_length=200)
    edited_body: str | None = Field(default=None, min_length=5, max_length=5000)
    is_pinned: bool = False


class AiDraftResponse(BaseModel):
    id: uuid.UUID
    draft_type: str
    title: str
    body: str
    status: str
    published_entity_id: uuid.UUID | None
    confirmed_at: datetime | None
    created_at: datetime


# ---------------------------------------------------------------------------
# Conversational Analytics (NL -> Validated Filter Spec -> Report Engine)
# ---------------------------------------------------------------------------
class ValidatedAnalyticsSpec(BaseModel):
    report_code: AllowedReportCodeLiteral
    group_by: str
    metric: str
    metric_definition: str
    unit: Literal["count", "minutes", "days", "inr"]
    date_from: date | None = None
    date_to: date | None = None


class ConversationalAnalyticsRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=1000)
    branch_id: uuid.UUID | None = None
    dept_id: uuid.UUID | None = None
    date_from: date | None = None
    date_to: date | None = None


class AnalyticsSeriesPoint(BaseModel):
    label: str
    value: Decimal
    unit: str


class ConversationalAnalyticsResponse(BaseModel):
    redacted_query: str
    report_code: str
    report_name: str
    metric_definition: str
    resolved_filters: dict[str, str | None]
    chart_series: list[AnalyticsSeriesPoint]
    table_columns: list[str]
    table_rows: list[dict[str, Any]]
    total_source_rows: int
    export_csv_path: str
    generated_at: datetime
