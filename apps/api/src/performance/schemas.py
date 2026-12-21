"""Pydantic v2 request/response schemas for V2 Core Performance Management (`Decimal`-strict)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

CycleTypeLiteral = Literal["quarterly", "half_yearly", "annual"]
CycleStatusLiteral = Literal[
    "draft",
    "goal_setting",
    "review_open",
    "calibration",
    "published",
    "closed",
]
GoalCategoryLiteral = Literal["individual", "department", "company"]
GoalMetricUnitLiteral = Literal["percentage", "number", "currency", "boolean"]
FeedbackTypeLiteral = Literal["team_lead", "peer", "skip_level"]


# ---------------------------------------------------------------------------
# 1. Performance Review Cycles
# ---------------------------------------------------------------------------
class PerformanceCycleCreateRequest(BaseModel):
    legal_entity_id: uuid.UUID | None = None
    code: str = Field(..., min_length=3, max_length=48)
    name: str = Field(..., min_length=3, max_length=200)
    cycle_type: CycleTypeLiteral = "annual"
    period_start: date
    period_end: date
    self_review_due_date: date | None = None
    manager_review_due_date: date | None = None
    rating_scale_max: Literal[5, 10] = 5
    auto_enroll_active_employees: bool = True


class PerformanceCycleStatusUpdateRequest(BaseModel):
    status: CycleStatusLiteral


class PerformanceCycleResponse(BaseModel):
    id: uuid.UUID
    legal_entity_id: uuid.UUID
    code: str
    name: str
    cycle_type: str
    period_start: date
    period_end: date
    self_review_due_date: date | None
    manager_review_due_date: date | None
    rating_scale_max: int
    rating_bands: list[dict[str, Any]]
    status: str
    enrolled_count: int = 0
    created_at: datetime


# ---------------------------------------------------------------------------
# 2. Weighted Goals / OKRs & KPIs
# ---------------------------------------------------------------------------
class GoalCreateRequest(BaseModel):
    cycle_id: uuid.UUID
    employee_id: uuid.UUID | None = None
    dept_id: uuid.UUID | None = None
    title: str = Field(..., min_length=3, max_length=240)
    description: str | None = Field(default=None, max_length=2000)
    category: GoalCategoryLiteral = "individual"
    metric_unit: GoalMetricUnitLiteral = "percentage"
    target_value: Decimal = Field(default=Decimal("100.00"), gt=Decimal("0.00"))
    weightage: Decimal = Field(..., gt=Decimal("0.00"), le=Decimal("100.00"))


class GoalProgressUpdateRequest(BaseModel):
    achieved_value: Decimal = Field(..., ge=Decimal("0.00"))
    self_rating: Decimal | None = Field(default=None, ge=Decimal("1.00"), le=Decimal("10.00"))
    manager_rating: Decimal | None = Field(default=None, ge=Decimal("1.00"), le=Decimal("10.00"))
    status: Literal["active", "completed", "cancelled"] | None = None


class GoalResponse(BaseModel):
    id: uuid.UUID
    cycle_id: uuid.UUID
    employee_id: uuid.UUID
    emp_code: str
    emp_name: str
    dept_id: uuid.UUID | None
    title: str
    description: str | None
    category: str
    metric_unit: str
    target_value: Decimal
    achieved_value: Decimal
    progress_pct: Decimal
    weightage: Decimal
    self_rating: Decimal | None
    manager_rating: Decimal | None
    status: str
    created_at: datetime


# ---------------------------------------------------------------------------
# 3. Appraisal Reviews, Calibration & Merit Increment Handoff
# ---------------------------------------------------------------------------
class SelfAssessmentSubmitRequest(BaseModel):
    self_rating: Decimal = Field(..., ge=Decimal("1.00"), le=Decimal("10.00"))
    self_achievements: str = Field(..., min_length=5, max_length=4000)
    self_challenges: str | None = Field(default=None, max_length=3000)


class ManagerEvaluationSubmitRequest(BaseModel):
    manager_rating: Decimal = Field(..., ge=Decimal("1.00"), le=Decimal("10.00"))
    manager_feedback: str = Field(..., min_length=5, max_length=4000)
    promotion_recommended: bool = False
    recommended_designation_id: uuid.UUID | None = None
    increment_pct: Decimal | None = Field(default=None, ge=Decimal("0.00"), le=Decimal("200.00"))


class CalibrationDecisionRequest(BaseModel):
    calibrated_rating: Decimal = Field(..., ge=Decimal("1.00"), le=Decimal("10.00"))
    calibration_notes: str | None = Field(default=None, max_length=2000)
    promotion_recommended: bool = False
    recommended_designation_id: uuid.UUID | None = None
    increment_pct: Decimal | None = Field(default=None, ge=Decimal("0.00"), le=Decimal("200.00"))
    proposed_annual_ctc: Decimal | None = Field(default=None, gt=Decimal("0.00"))
    comp_effective_from: date | None = None
    release_to_employee: bool = False


class ApplyCompRevisionRequest(BaseModel):
    effective_from: date
    increment_pct: Decimal | None = Field(default=None, ge=Decimal("0.00"), le=Decimal("200.00"))
    proposed_annual_ctc: Decimal | None = Field(default=None, gt=Decimal("0.00"))
    apply_promotion_job_change: bool = True


class FeedbackNoteCreateRequest(BaseModel):
    feedback_type: FeedbackTypeLiteral = "team_lead"
    rating: Decimal | None = Field(default=None, ge=Decimal("1.00"), le=Decimal("10.00"))
    strengths: str = Field(..., min_length=3, max_length=2000)
    improvements: str | None = Field(default=None, max_length=2000)


class FeedbackNoteResponse(BaseModel):
    id: uuid.UUID
    review_id: uuid.UUID
    author_membership_id: uuid.UUID
    feedback_type: str
    rating: Decimal | None
    strengths: str | None
    improvements: str | None
    created_at: datetime


class AppraisalReviewResponse(BaseModel):
    id: uuid.UUID
    cycle_id: uuid.UUID
    cycle_code: str
    cycle_name: str
    rating_scale_max: int
    employee_id: uuid.UUID
    emp_code: str
    emp_name: str
    status: str
    weighted_goal_score: Decimal | None
    self_rating: Decimal | None
    self_achievements: str | None
    self_challenges: str | None
    self_submitted_at: datetime | None
    manager_rating: Decimal | None
    manager_feedback: str | None
    manager_submitted_at: datetime | None
    calibrated_rating: Decimal | None
    final_band_code: str | None
    calibration_notes: str | None
    promotion_recommended: bool
    recommended_designation_id: uuid.UUID | None
    increment_pct: Decimal | None
    proposed_annual_ctc: Decimal | None
    comp_effective_from: date | None
    comp_revision_applied: bool
    comp_history_id: uuid.UUID | None
    released_at: datetime | None
    employee_acknowledged_at: datetime | None
    feedback_notes: list[FeedbackNoteResponse] = Field(default_factory=list)
