"""SQLAlchemy 2.0 ORM models for Version 2 Core Performance Management (REQ-PMS-001..003, ST-802)."""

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


class PerformanceCycle(TenantScopedMixin, Base):
    """Quarterly, Half-Yearly, or Annual Performance Review Cycle (REQ-PMS-002)."""

    __tablename__ = "performance_cycles"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_performance_cycles_tenant_id"),
        UniqueConstraint("tenant_id", "code", name="uq_performance_cycles_code"),
        CheckConstraint("period_end >= period_start", name="ck_perf_cycle_dates"),
        CheckConstraint("rating_scale_max IN (5, 10)", name="ck_perf_cycle_scale"),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_perf_cycle_entity",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    code: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    cycle_type: Mapped[str] = mapped_column(
        String(24), nullable=False, default="annual", server_default=text("'annual'")
    )
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    self_review_due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    manager_review_due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    rating_scale_max: Mapped[int] = mapped_column(
        Integer, nullable=False, default=5, server_default=text("5")
    )
    rating_bands_jsonb: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="draft", server_default=text("'draft'")
    )


class PerformanceGoal(TenantScopedMixin, Base):
    """Weighted KPI / OKR Goal aligned to Individual, Department, or Company objectives (REQ-PMS-001)."""

    __tablename__ = "performance_goals"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_performance_goals_tenant_id"),
        CheckConstraint("weightage > 0 AND weightage <= 100", name="ck_perf_goal_weightage"),
        CheckConstraint("progress_pct >= 0 AND progress_pct <= 100", name="ck_perf_goal_progress"),
        Index("ix_perf_goals_tenant_cycle_emp", "tenant_id", "cycle_id", "employee_id"),
        ForeignKeyConstraint(
            ["tenant_id", "cycle_id"],
            ["performance_cycles.tenant_id", "performance_cycles.id"],
            name="fk_perf_goal_cycle",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_perf_goal_employee",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "dept_id"],
            ["departments.tenant_id", "departments.id"],
            name="fk_perf_goal_dept",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    cycle_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    dept_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)

    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(
        String(32), nullable=False, default="individual", server_default=text("'individual'")
    )
    metric_unit: Mapped[str] = mapped_column(
        String(32), nullable=False, default="percentage", server_default=text("'percentage'")
    )
    target_value: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("100.00"), server_default=text("100.00")
    )
    achieved_value: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    progress_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00"), server_default=text("0.00")
    )
    weightage: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    self_rating: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    manager_rating: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="active", server_default=text("'active'")
    )


class AppraisalReview(TenantScopedMixin, Base):
    """Employee Appraisal Record: Self-Review, Manager Review, Calibration & Increment Link."""

    __tablename__ = "appraisal_reviews"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_appraisal_reviews_tenant_id"),
        UniqueConstraint("tenant_id", "cycle_id", "employee_id", name="uq_appraisal_cycle_employee"),
        CheckConstraint("increment_pct IS NULL OR increment_pct >= 0", name="ck_appraisal_inc_non_neg"),
        CheckConstraint(
            "proposed_annual_ctc IS NULL OR proposed_annual_ctc >= 0",
            name="ck_appraisal_ctc_non_neg",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "cycle_id"],
            ["performance_cycles.tenant_id", "performance_cycles.id"],
            name="fk_appraisal_cycle",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_appraisal_employee",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "reviewer_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_appraisal_reviewer",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "calibrator_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_appraisal_calibrator",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "recommended_designation_id"],
            ["designations.tenant_id", "designations.id"],
            name="fk_appraisal_rec_desig",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "comp_history_id"],
            ["employee_comp_history.tenant_id", "employee_comp_history.id"],
            name="fk_appraisal_comp_hist",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    cycle_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    reviewer_membership_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    calibrator_membership_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending_self", server_default=text("'pending_self'")
    )
    weighted_goal_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)

    self_rating: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    self_achievements: Mapped[str | None] = mapped_column(Text, nullable=True)
    self_challenges: Mapped[str | None] = mapped_column(Text, nullable=True)
    self_submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    manager_rating: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    manager_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    manager_submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    calibrated_rating: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    final_band_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    calibration_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    promotion_recommended: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    recommended_designation_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    increment_pct: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    proposed_annual_ctc: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    comp_effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    comp_revision_applied: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    comp_history_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)

    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    employee_acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class AppraisalFeedbackNote(TenantScopedMixin, Base):
    """Structured Team-Lead, Peer, or Skip-Level feedback attached to an AppraisalReview."""

    __tablename__ = "appraisal_feedback_notes"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_appraisal_feedback_tenant_id"),
        UniqueConstraint(
            "tenant_id",
            "review_id",
            "author_membership_id",
            name="uq_appraisal_feedback_author",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "review_id"],
            ["appraisal_reviews.tenant_id", "appraisal_reviews.id"],
            name="fk_feedback_review",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "author_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_feedback_author",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    review_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    author_membership_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    feedback_type: Mapped[str] = mapped_column(
        String(24), nullable=False, default="team_lead", server_default=text("'team_lead'")
    )
    rating: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    strengths: Mapped[str | None] = mapped_column(Text, nullable=True)
    improvements: Mapped[str | None] = mapped_column(Text, nullable=True)
