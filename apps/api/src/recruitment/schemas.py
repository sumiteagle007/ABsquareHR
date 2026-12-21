"""Pydantic v2 request/response schemas for V2 Recruitment & ATS (`Decimal`-strict)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

EmploymentTypeLiteral = Literal["full_time", "part_time", "contract", "intern", "consultant"]
WorkModeLiteral = Literal["onsite", "hybrid", "remote"]
CandidateSourceLiteral = Literal["careers_page", "referral", "linkedin", "agency", "direct"]
InterviewModeLiteral = Literal["video", "in_person", "phone"]
InterviewRecommendationLiteral = Literal["strong_hire", "hire", "hold", "no_hire"]


# ---------------------------------------------------------------------------
# 1. Manpower Requisitions
# ---------------------------------------------------------------------------
class RequisitionCreateRequest(BaseModel):
    legal_entity_id: uuid.UUID | None = None
    branch_id: uuid.UUID
    dept_id: uuid.UUID
    designation_id: uuid.UUID
    title: str = Field(..., min_length=3, max_length=200)
    employment_type: EmploymentTypeLiteral = "full_time"
    headcount: int = Field(default=1, ge=1, le=500)
    budget_min_ctc: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    budget_max_ctc: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    target_hire_date: date | None = None
    justification: str = Field(..., min_length=5, max_length=2000)


class RequisitionDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"] = "approve"
    remarks: str | None = Field(default=None, max_length=500)


class RequisitionResponse(BaseModel):
    id: uuid.UUID
    req_code: str
    legal_entity_id: uuid.UUID
    branch_id: uuid.UUID
    dept_id: uuid.UUID
    designation_id: uuid.UUID
    title: str
    employment_type: str
    headcount: int
    hired_count: int
    budget_min_ctc: Decimal | None
    budget_max_ctc: Decimal | None
    target_hire_date: date | None
    justification: str
    status: str
    approved_at: datetime | None
    created_at: datetime


# ---------------------------------------------------------------------------
# 2. Job Postings & Public Hosted Careers Page
# ---------------------------------------------------------------------------
class JobPostingCreateRequest(BaseModel):
    requisition_id: uuid.UUID | None = None
    legal_entity_id: uuid.UUID | None = None
    branch_id: uuid.UUID
    dept_id: uuid.UUID
    designation_id: uuid.UUID
    title: str = Field(..., min_length=3, max_length=200)
    employment_type: EmploymentTypeLiteral = "full_time"
    work_mode: WorkModeLiteral = "onsite"
    experience_min_years: int = Field(default=0, ge=0, le=50)
    experience_max_years: int | None = Field(default=None, ge=0, le=50)
    description: str = Field(..., min_length=15, max_length=10000)
    skills: list[str] = Field(default_factory=list)
    openings_count: int = Field(default=1, ge=1, le=500)
    is_internal_referral_open: bool = True
    publish_immediately: bool = True


class JobPostingStatusUpdateRequest(BaseModel):
    status: Literal["published", "paused", "closed"]


class JobPostingResponse(BaseModel):
    id: uuid.UUID
    requisition_id: uuid.UUID | None
    branch_id: uuid.UUID
    dept_id: uuid.UUID
    designation_id: uuid.UUID
    slug: str
    title: str
    employment_type: str
    work_mode: str
    experience_min_years: int
    experience_max_years: int | None
    description: str
    skills: list[str]
    pipeline_stages: list[str]
    openings_count: int
    is_internal_referral_open: bool
    status: str
    published_at: datetime | None
    created_at: datetime


class PublicCareerJobItem(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    branch_name: str
    department_name: str
    employment_type: str
    work_mode: str
    experience_min_years: int
    experience_max_years: int | None
    description: str
    skills: list[str]
    openings_count: int
    published_at: datetime | None


class PublicCareerApplyRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=200)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=32)
    current_company: str | None = Field(default=None, max_length=160)
    total_experience_years: Decimal = Field(default=Decimal("0.0"), ge=Decimal("0.0"), le=Decimal("60.0"))
    expected_ctc: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    notice_period_days: int | None = Field(default=None, ge=0, le=365)
    resume_s3_key: str | None = None
    notes: str | None = Field(default=None, max_length=2000)


# ---------------------------------------------------------------------------
# 3. Candidates & Pipeline Stages
# ---------------------------------------------------------------------------
class CandidateCreateRequest(BaseModel):
    job_posting_id: uuid.UUID
    full_name: str = Field(..., min_length=2, max_length=200)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=32)
    source: CandidateSourceLiteral = "direct"
    current_company: str | None = Field(default=None, max_length=160)
    total_experience_years: Decimal = Field(default=Decimal("0.0"), ge=Decimal("0.0"), le=Decimal("60.0"))
    current_ctc: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    expected_ctc: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    notice_period_days: int | None = Field(default=None, ge=0, le=365)
    resume_s3_key: str | None = None
    notes: str | None = Field(default=None, max_length=2000)


class CandidateStageUpdateRequest(BaseModel):
    target_stage: str = Field(..., min_length=2, max_length=32)
    rejection_reason: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=1000)


class CandidateResponse(BaseModel):
    id: uuid.UUID
    job_posting_id: uuid.UUID
    job_title: str
    referred_by_employee_id: uuid.UUID | None
    full_name: str
    email: str
    phone: str | None
    source: str
    current_company: str | None
    total_experience_years: Decimal
    current_ctc: Decimal | None
    expected_ctc: Decimal | None
    notice_period_days: int | None
    resume_s3_key: str | None
    stage: str
    rejection_reason: str | None
    overall_score: Decimal | None
    notes: str | None
    created_at: datetime


# ---------------------------------------------------------------------------
# 4. Interviews & Structured Scorecards
# ---------------------------------------------------------------------------
class InterviewScheduleRequest(BaseModel):
    candidate_id: uuid.UUID
    interviewer_membership_id: uuid.UUID
    round_name: str = Field(..., min_length=2, max_length=120)
    scheduled_at: datetime
    duration_mins: int = Field(default=45, ge=15, le=300)
    mode: InterviewModeLiteral = "video"
    meeting_link_or_location: str | None = Field(default=None, max_length=500)


class InterviewScorecardSubmitRequest(BaseModel):
    rating: Decimal = Field(..., ge=Decimal("1.00"), le=Decimal("5.00"))
    competency_scores: dict[str, Decimal] = Field(default_factory=dict)
    recommendation: InterviewRecommendationLiteral
    feedback: str = Field(..., min_length=5, max_length=3000)


class InterviewResponse(BaseModel):
    id: uuid.UUID
    candidate_id: uuid.UUID
    candidate_name: str
    job_title: str
    interviewer_membership_id: uuid.UUID
    round_name: str
    scheduled_at: datetime
    duration_mins: int
    mode: str
    meeting_link_or_location: str | None
    status: str
    rating: Decimal | None
    competency_scores: dict[str, str]
    recommendation: str | None
    feedback: str | None
    submitted_at: datetime | None


# ---------------------------------------------------------------------------
# 5. Job Offers & Candidate Tokenized Acceptance
# ---------------------------------------------------------------------------
class JobOfferCreateRequest(BaseModel):
    candidate_id: uuid.UUID
    offered_annual_ctc: Decimal = Field(..., gt=Decimal("0.00"))
    joining_bonus: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    proposed_doj: date
    valid_days: int = Field(default=7, ge=1, le=30)
    custom_letter_template: str | None = None


class JobOfferResponse(BaseModel):
    id: uuid.UUID
    offer_number: str
    candidate_id: uuid.UUID
    candidate_name: str
    job_posting_id: uuid.UUID
    job_title: str
    pre_joiner_id: uuid.UUID | None
    offered_annual_ctc: Decimal | None
    joining_bonus: Decimal | None
    proposed_doj: date
    offer_expires_at: datetime
    status: str
    budget_warnings: list[str] = Field(default_factory=list)
    candidate_portal_token: str | None = None
    responded_at: datetime | None
    decline_reason: str | None
    created_at: datetime


class PublicOfferDecisionRequest(BaseModel):
    tenant_id: uuid.UUID
    portal_token: str = Field(..., min_length=16, max_length=256)
    decision: Literal["accept", "decline"]
    decline_reason: str | None = Field(default=None, max_length=500)
