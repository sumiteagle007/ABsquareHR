"""Sprint 9 (Version 2): Recruitment, ATS Pipeline, Interview Scorecards, Careers & Offers.

Revision ID: 20261218_0008
Revises: 20261218_0007
Create Date: 2026-12-18
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261218_0008"
down_revision: str | None = "20261218_0007"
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
    # 1. Manpower Requisitions (REQ-REC-001)
    op.create_table(
        "job_requisitions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("legal_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dept_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("designation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requested_by_membership_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("approved_by_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("req_code", sa.String(48), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("employment_type", sa.String(32), nullable=False, server_default=sa.text("'full_time'")),
        sa.Column("headcount", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("hired_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("budget_min_ctc", sa.Numeric(14, 2), nullable=True),
        sa.Column("budget_max_ctc", sa.Numeric(14, 2), nullable=True),
        sa.Column("target_hire_date", sa.Date(), nullable=True),
        sa.Column("justification", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default=sa.text("'pending_approval'")),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_job_requisitions_tenant_id"),
        sa.UniqueConstraint("tenant_id", "req_code", name="uq_job_requisitions_code"),
        sa.CheckConstraint("headcount >= 1 AND hired_count >= 0", name="ck_job_req_headcount"),
        sa.CheckConstraint(
            "budget_max_ctc IS NULL OR budget_min_ctc IS NULL OR budget_max_ctc >= budget_min_ctc",
            name="ck_job_req_budget_range",
        ),
        sa.ForeignKeyConstraint(["tenant_id", "legal_entity_id"], ["legal_entities.tenant_id", "legal_entities.id"], name="fk_job_req_entity"),
        sa.ForeignKeyConstraint(["tenant_id", "branch_id"], ["branches.tenant_id", "branches.id"], name="fk_job_req_branch"),
        sa.ForeignKeyConstraint(["tenant_id", "dept_id"], ["departments.tenant_id", "departments.id"], name="fk_job_req_dept"),
        sa.ForeignKeyConstraint(["tenant_id", "designation_id"], ["designations.tenant_id", "designations.id"], name="fk_job_req_desig"),
        sa.ForeignKeyConstraint(["tenant_id", "requested_by_membership_id"], ["tenant_memberships.tenant_id", "tenant_memberships.id"], name="fk_job_req_requester"),
        sa.ForeignKeyConstraint(["tenant_id", "approved_by_membership_id"], ["tenant_memberships.tenant_id", "tenant_memberships.id"], name="fk_job_req_approver"),
    )
    _enable_force_rls("job_requisitions")

    # 2. Job Openings / Hosted Careers Postings (REQ-REC-001)
    op.create_table(
        "job_postings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("requisition_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("legal_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dept_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("designation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(140), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("employment_type", sa.String(32), nullable=False, server_default=sa.text("'full_time'")),
        sa.Column("work_mode", sa.String(24), nullable=False, server_default=sa.text("'onsite'")),
        sa.Column("experience_min_years", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("experience_max_years", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("skills_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column(
            "pipeline_stages_jsonb",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text(
                '\'["applied","screening","interview","selected","offered","hired","rejected"]\'::jsonb'
            ),
        ),
        sa.Column("openings_count", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("is_internal_referral_open", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("status", sa.String(24), nullable=False, server_default=sa.text("'draft'")),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_job_postings_tenant_id"),
        sa.UniqueConstraint("tenant_id", "slug", name="uq_job_postings_slug"),
        sa.ForeignKeyConstraint(["tenant_id", "requisition_id"], ["job_requisitions.tenant_id", "job_requisitions.id"], name="fk_job_post_req"),
        sa.ForeignKeyConstraint(["tenant_id", "legal_entity_id"], ["legal_entities.tenant_id", "legal_entities.id"], name="fk_job_post_entity"),
        sa.ForeignKeyConstraint(["tenant_id", "branch_id"], ["branches.tenant_id", "branches.id"], name="fk_job_post_branch"),
        sa.ForeignKeyConstraint(["tenant_id", "dept_id"], ["departments.tenant_id", "departments.id"], name="fk_job_post_dept"),
        sa.ForeignKeyConstraint(["tenant_id", "designation_id"], ["designations.tenant_id", "designations.id"], name="fk_job_post_desig"),
    )
    _enable_force_rls("job_postings")

    # 3. Candidates / Applicants (REQ-REC-002)
    op.create_table(
        "candidates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("job_posting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("referred_by_employee_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("phone", sa.String(32), nullable=True),
        sa.Column("source", sa.String(32), nullable=False, server_default=sa.text("'careers_page'")),
        sa.Column("current_company", sa.String(160), nullable=True),
        sa.Column("total_experience_years", sa.Numeric(4, 1), nullable=False, server_default=sa.text("0.0")),
        sa.Column("current_ctc", sa.Numeric(14, 2), nullable=True),
        sa.Column("expected_ctc", sa.Numeric(14, 2), nullable=True),
        sa.Column("notice_period_days", sa.Integer(), nullable=True),
        sa.Column("resume_s3_key", sa.Text(), nullable=True),
        sa.Column("stage", sa.String(32), nullable=False, server_default=sa.text("'applied'")),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("overall_score", sa.Numeric(4, 2), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_candidates_tenant_id"),
        sa.UniqueConstraint("tenant_id", "job_posting_id", "email", name="uq_candidates_job_email"),
        sa.ForeignKeyConstraint(["tenant_id", "job_posting_id"], ["job_postings.tenant_id", "job_postings.id"], name="fk_cand_job"),
        sa.ForeignKeyConstraint(["tenant_id", "referred_by_employee_id"], ["employees.tenant_id", "employees.id"], name="fk_cand_referrer"),
    )
    op.create_index(
        "ix_candidates_tenant_job_stage",
        "candidates",
        ["tenant_id", "job_posting_id", "stage"],
        unique=False,
    )
    _enable_force_rls("candidates")

    # 4. Candidate Interview Rounds & Scorecards (REQ-REC-002)
    op.create_table(
        "candidate_interviews",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("candidate_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("interviewer_membership_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("round_name", sa.String(120), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_mins", sa.Integer(), nullable=False, server_default=sa.text("45")),
        sa.Column("mode", sa.String(24), nullable=False, server_default=sa.text("'video'")),
        sa.Column("meeting_link_or_location", sa.Text(), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default=sa.text("'scheduled'")),
        sa.Column("rating", sa.Numeric(3, 2), nullable=True),
        sa.Column("competency_scores_jsonb", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("recommendation", sa.String(24), nullable=True),
        sa.Column("feedback", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.CheckConstraint("rating IS NULL OR (rating >= 1.00 AND rating <= 5.00)", name="ck_interview_rating_bounds"),
        sa.ForeignKeyConstraint(["tenant_id", "candidate_id"], ["candidates.tenant_id", "candidates.id"], name="fk_interview_cand"),
        sa.ForeignKeyConstraint(["tenant_id", "interviewer_membership_id"], ["tenant_memberships.tenant_id", "tenant_memberships.id"], name="fk_interview_member"),
    )
    _enable_force_rls("candidate_interviews")

    # 5. Job Offers & Pre-Joiner Handoff (REQ-REC-002)
    op.create_table(
        "job_offers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("candidate_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("job_posting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("pre_joiner_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("offer_number", sa.String(48), nullable=False),
        sa.Column("offered_annual_ctc", sa.Numeric(14, 2), nullable=False),
        sa.Column("joining_bonus", sa.Numeric(14, 2), nullable=False, server_default=sa.text("0.00")),
        sa.Column("proposed_doj", sa.Date(), nullable=False),
        sa.Column("offer_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("portal_token_hash", sa.String(128), nullable=False),
        sa.Column("letter_body", sa.Text(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default=sa.text("'sent'")),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decline_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_job_offers_tenant_id"),
        sa.UniqueConstraint("tenant_id", "offer_number", name="uq_job_offers_number"),
        sa.CheckConstraint("offered_annual_ctc >= 0 AND joining_bonus >= 0", name="ck_job_offer_non_negative"),
        sa.ForeignKeyConstraint(["tenant_id", "candidate_id"], ["candidates.tenant_id", "candidates.id"], name="fk_offer_cand"),
        sa.ForeignKeyConstraint(["tenant_id", "job_posting_id"], ["job_postings.tenant_id", "job_postings.id"], name="fk_offer_job"),
        sa.ForeignKeyConstraint(["tenant_id", "pre_joiner_id"], ["pre_joiners.tenant_id", "pre_joiners.id"], name="fk_offer_pre_joiner"),
    )
    _enable_force_rls("job_offers")


def downgrade() -> None:
    for tbl in (
        "job_offers",
        "candidate_interviews",
        "candidates",
        "job_postings",
        "job_requisitions",
    ):
        op.drop_table(tbl)
