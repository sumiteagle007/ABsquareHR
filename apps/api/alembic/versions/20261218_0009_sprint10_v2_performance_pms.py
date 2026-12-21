"""Sprint 10 (Version 2): Performance Management — Review Cycles, Weighted KPIs, Appraisals & Feedback.

Revision ID: 20261218_0009
Revises: 20261218_0008
Create Date: 2026-12-18
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261218_0009"
down_revision: str | None = "20261218_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _enable_force_rls(table_name: str) -> None:
    op.execute(f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY;")
    op.execute(f"ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY;")
    op.execute(
        f"""
        CREATE POLICY tenant_isolation_policy ON {table_name}
          USING (tenant_id = app.current_tenant_id())
          WITH CHECK (tenant_id = app.current_tenant_id());
        """
    )


def upgrade() -> None:
    # Ensure employee_comp_history supports composite (tenant_id, id) FK from appraisal_reviews
    op.create_unique_constraint(
        "uq_employee_comp_history_tenant_id",
        "employee_comp_history",
        ["tenant_id", "id"],
    )

    # 1. Performance Review Cycles (REQ-PMS-002)
    op.create_table(
        "performance_cycles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("legal_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(48), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("cycle_type", sa.String(24), nullable=False, server_default=sa.text("'annual'")),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("self_review_due_date", sa.Date(), nullable=True),
        sa.Column("manager_review_due_date", sa.Date(), nullable=True),
        sa.Column("rating_scale_max", sa.Integer(), nullable=False, server_default=sa.text("5")),
        sa.Column(
            "rating_bands_jsonb",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("status", sa.String(24), nullable=False, server_default=sa.text("'draft'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_performance_cycles_tenant_id"),
        sa.UniqueConstraint("tenant_id", "code", name="uq_performance_cycles_code"),
        sa.CheckConstraint("period_end >= period_start", name="ck_perf_cycle_dates"),
        sa.CheckConstraint("rating_scale_max IN (5, 10)", name="ck_perf_cycle_scale"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_perf_cycle_entity",
        ),
    )
    _enable_force_rls("performance_cycles")

    # 2. Employee Weighted Goals / OKRs & KPIs (REQ-PMS-001)
    op.create_table(
        "performance_goals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("cycle_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dept_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(32), nullable=False, server_default=sa.text("'individual'")),
        sa.Column("metric_unit", sa.String(32), nullable=False, server_default=sa.text("'percentage'")),
        sa.Column("target_value", sa.Numeric(14, 2), nullable=False, server_default=sa.text("100.00")),
        sa.Column("achieved_value", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("progress_pct", sa.Numeric(5, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("weightage", sa.Numeric(5, 2), nullable=False),
        sa.Column("self_rating", sa.Numeric(4, 2), nullable=True),
        sa.Column("manager_rating", sa.Numeric(4, 2), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default=sa.text("'active'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_performance_goals_tenant_id"),
        sa.CheckConstraint("weightage > 0 AND weightage <= 100", name="ck_perf_goal_weightage"),
        sa.CheckConstraint("progress_pct >= 0 AND progress_pct <= 100", name="ck_perf_goal_progress"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "cycle_id"],
            ["performance_cycles.tenant_id", "performance_cycles.id"],
            name="fk_perf_goal_cycle",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_perf_goal_employee",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "dept_id"],
            ["departments.tenant_id", "departments.id"],
            name="fk_perf_goal_dept",
        ),
    )
    op.create_index(
        "ix_perf_goals_tenant_cycle_emp",
        "performance_goals",
        ["tenant_id", "cycle_id", "employee_id"],
        unique=False,
    )
    _enable_force_rls("performance_goals")

    # 3. Appraisal Reviews, Calibration & Compensation Revision Handoff (REQ-PMS-002, REQ-PMS-003)
    op.create_table(
        "appraisal_reviews",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("cycle_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reviewer_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("calibrator_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default=sa.text("'pending_self'")),
        sa.Column("weighted_goal_score", sa.Numeric(4, 2), nullable=True),
        sa.Column("self_rating", sa.Numeric(4, 2), nullable=True),
        sa.Column("self_achievements", sa.Text(), nullable=True),
        sa.Column("self_challenges", sa.Text(), nullable=True),
        sa.Column("self_submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("manager_rating", sa.Numeric(4, 2), nullable=True),
        sa.Column("manager_feedback", sa.Text(), nullable=True),
        sa.Column("manager_submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("calibrated_rating", sa.Numeric(4, 2), nullable=True),
        sa.Column("final_band_code", sa.String(32), nullable=True),
        sa.Column("calibration_notes", sa.Text(), nullable=True),
        sa.Column("promotion_recommended", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("recommended_designation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("increment_pct", sa.Numeric(6, 2), nullable=True),
        sa.Column("proposed_annual_ctc", sa.Numeric(14, 2), nullable=True),
        sa.Column("comp_effective_from", sa.Date(), nullable=True),
        sa.Column("comp_revision_applied", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("comp_history_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("employee_acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_appraisal_reviews_tenant_id"),
        sa.UniqueConstraint("tenant_id", "cycle_id", "employee_id", name="uq_appraisal_cycle_employee"),
        sa.CheckConstraint("increment_pct IS NULL OR increment_pct >= 0", name="ck_appraisal_inc_non_neg"),
        sa.CheckConstraint(
            "proposed_annual_ctc IS NULL OR proposed_annual_ctc >= 0",
            name="ck_appraisal_ctc_non_neg",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "cycle_id"],
            ["performance_cycles.tenant_id", "performance_cycles.id"],
            name="fk_appraisal_cycle",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_appraisal_employee",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "reviewer_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_appraisal_reviewer",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "calibrator_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_appraisal_calibrator",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "recommended_designation_id"],
            ["designations.tenant_id", "designations.id"],
            name="fk_appraisal_rec_desig",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "comp_history_id"],
            ["employee_comp_history.tenant_id", "employee_comp_history.id"],
            name="fk_appraisal_comp_hist",
        ),
    )
    _enable_force_rls("appraisal_reviews")

    # 4. Structured Team-Lead / Peer / Skip-Level Feedback Notes (REQ-PMS-002)
    op.create_table(
        "appraisal_feedback_notes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("review_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("author_membership_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("feedback_type", sa.String(24), nullable=False, server_default=sa.text("'team_lead'")),
        sa.Column("rating", sa.Numeric(4, 2), nullable=True),
        sa.Column("strengths", sa.Text(), nullable=True),
        sa.Column("improvements", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_appraisal_feedback_tenant_id"),
        sa.UniqueConstraint(
            "tenant_id",
            "review_id",
            "author_membership_id",
            name="uq_appraisal_feedback_author",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "review_id"],
            ["appraisal_reviews.tenant_id", "appraisal_reviews.id"],
            name="fk_feedback_review",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "author_membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_feedback_author",
        ),
    )
    _enable_force_rls("appraisal_feedback_notes")


def downgrade() -> None:
    for tbl in (
        "appraisal_feedback_notes",
        "appraisal_reviews",
        "performance_goals",
        "performance_cycles",
    ):
        op.drop_table(tbl)
    op.drop_constraint("uq_employee_comp_history_tenant_id", "employee_comp_history", type_="unique")
