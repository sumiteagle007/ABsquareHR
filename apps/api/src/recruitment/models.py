"""SQLAlchemy ORM models for Version 2 Recruitment & ATS (REQ-REC-001..002, ST-801)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.core.models import Base, TenantScopedMixin, uuid7


class JobRequisition(TenantScopedMixin, Base):
    """Manpower requisition with headcount & CTC budget approval (REQ-REC-001)."""

    __tablename__ = "job_requisitions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_job_requisitions_tenant_id"),
        UniqueConstraint("tenant_id", "req_code", name="uq_job_requisitions_code"),
        CheckConstraint("headcount >= 1 AND hired_count >= 0", name="ck_job_req_headcount"),
        CheckConstraint(
            "budget_max_ctc IS NULL OR budget_min_ctc IS NULL OR budget_max_ctc >= budget_min_ctc",
            name="ck_job_req_budget_range",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_job_req_entity",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "branch_id"],
            ["branches.tenant_id", "branches.id"],
            name="fk_job_req_branch",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "dept_id"],
            ["departments.tenant_id", "departments.id"],
            name="fk_job_req_dept",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "designation_id"],
            ["designations.tenant_id", "designations.id"],
            name="fk_job_req_desig",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "requested_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_job_req_requester",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "approved_by_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_job_req_approver",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    branch_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    dept_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    designation_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    requested_by_membership_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), nullable=False
    )
    approved_by_membership_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    req_code: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    employment_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="full_time", server_default=text("'full_time'")
    )
    headcount: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    hired_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    budget_min_ctc: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    budget_max_ctc: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    target_hire_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    justification: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending_approval",
        server_default=text("'pending_approval'"),
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class JobPosting(TenantScopedMixin, Base):
    """Published/draft job opening powering internal referrals & hosted Careers Page (REQ-REC-001)."""

    __tablename__ = "job_postings"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_job_postings_tenant_id"),
        UniqueConstraint("tenant_id", "slug", name="uq_job_postings_slug"),
        ForeignKeyConstraint(
            ["tenant_id", "requisition_id"],
            ["job_requisitions.tenant_id", "job_requisitions.id"],
            name="fk_job_post_req",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_job_post_entity",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "branch_id"],
            ["branches.tenant_id", "branches.id"],
            name="fk_job_post_branch",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "dept_id"],
            ["departments.tenant_id", "departments.id"],
            name="fk_job_post_dept",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "designation_id"],
            ["designations.tenant_id", "designations.id"],
            name="fk_job_post_desig",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    requisition_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    branch_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    dept_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    designation_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    slug: Mapped[str] = mapped_column(String(140), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    employment_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="full_time", server_default=text("'full_time'")
    )
    work_mode: Mapped[str] = mapped_column(
        String(24), nullable=False, default="onsite", server_default=text("'onsite'")
    )
    experience_min_years: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    experience_max_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    skills_jsonb: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    pipeline_stages_jsonb: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: [
            "applied",
            "screening",
            "interview",
            "selected",
            "offered",
            "hired",
            "rejected",
        ],
    )
    openings_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    is_internal_referral_open: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="draft", server_default=text("'draft'")
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Candidate(TenantScopedMixin, Base):
    """Applicant record tracked across configurable hiring pipeline stages (REQ-REC-002)."""

    __tablename__ = "candidates"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_candidates_tenant_id"),
        UniqueConstraint("tenant_id", "job_posting_id", "email", name="uq_candidates_job_email"),
        Index("ix_candidates_tenant_job_stage", "tenant_id", "job_posting_id", "stage"),
        ForeignKeyConstraint(
            ["tenant_id", "job_posting_id"],
            ["job_postings.tenant_id", "job_postings.id"],
            name="fk_cand_job",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "referred_by_employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_cand_referrer",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    job_posting_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    referred_by_employee_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source: Mapped[str] = mapped_column(
        String(32), nullable=False, default="careers_page", server_default=text("'careers_page'")
    )
    current_company: Mapped[str | None] = mapped_column(String(160), nullable=True)
    total_experience_years: Mapped[Decimal] = mapped_column(
        Numeric(4, 1), nullable=False, default=Decimal("0.0"), server_default=text("0.0")
    )
    current_ctc: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    expected_ctc: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    notice_period_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    resume_s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    stage: Mapped[str] = mapped_column(
        String(32), nullable=False, default="applied", server_default=text("'applied'")
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    overall_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class CandidateInterview(TenantScopedMixin, Base):
    """Scheduled interview round and structured interviewer scorecard (REQ-REC-002)."""

    __tablename__ = "candidate_interviews"
    __table_args__ = (
        CheckConstraint(
            "rating IS NULL OR (rating >= 1.00 AND rating <= 5.00)",
            name="ck_interview_rating_bounds",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "candidate_id"],
            ["candidates.tenant_id", "candidates.id"],
            name="fk_interview_cand",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "interviewer_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_interview_member",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    interviewer_membership_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), nullable=False
    )
    round_name: Mapped[str] = mapped_column(String(120), nullable=False)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_mins: Mapped[int] = mapped_column(
        Integer, nullable=False, default=45, server_default=text("45")
    )
    mode: Mapped[str] = mapped_column(
        String(24), nullable=False, default="video", server_default=text("'video'")
    )
    meeting_link_or_location: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="scheduled", server_default=text("'scheduled'")
    )
    rating: Mapped[Decimal | None] = mapped_column(Numeric(3, 2), nullable=True)
    competency_scores_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    recommendation: Mapped[str | None] = mapped_column(String(24), nullable=True)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class JobOffer(TenantScopedMixin, Base):
    """Formal job offer with tokenized candidate acceptance & Pre-Joiner link (REQ-REC-002)."""

    __tablename__ = "job_offers"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_job_offers_tenant_id"),
        UniqueConstraint("tenant_id", "offer_number", name="uq_job_offers_number"),
        CheckConstraint(
            "offered_annual_ctc >= 0 AND joining_bonus >= 0",
            name="ck_job_offer_non_negative",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "candidate_id"],
            ["candidates.tenant_id", "candidates.id"],
            name="fk_offer_cand",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "job_posting_id"],
            ["job_postings.tenant_id", "job_postings.id"],
            name="fk_offer_job",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "pre_joiner_id"],
            ["pre_joiners.tenant_id", "pre_joiners.id"],
            name="fk_offer_pre_joiner",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    job_posting_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    pre_joiner_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    offer_number: Mapped[str] = mapped_column(String(48), nullable=False)
    offered_annual_ctc: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    joining_bonus: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    proposed_doj: Mapped[date] = mapped_column(Date, nullable=False)
    offer_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    portal_token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    letter_body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="sent", server_default=text("'sent'")
    )
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decline_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
