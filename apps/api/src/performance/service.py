"""Core Performance Management Service Layer (REQ-PMS-001..003, ST-802).

Covers Review Cycles, Weighted Goals/OKRs, Self-Assessment, Manager Evaluation,
Team-Lead/Peer Feedback, Calibration, Effective-Dated Increment/Promotion Handoff,
and Appraisal Letter (%PDF-1.4) generation.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from src.employees.models import Employee, EmployeeCompHistory, EmployeeJobHistory
from src.employees.validation import validate_non_overlapping_effective_date
from src.identity.dependencies import (
    build_employee_target_context,
    load_actor_grants,
    load_actor_reporting_sets,
)
from src.identity.rbac import (
    DataScope,
    RoleGrantTuple,
    TargetResourceContext,
    evaluate_tuple_permission,
)
from src.identity.service import write_audit_log
from src.notifications.service import dispatch_notification
from src.onboarding.models import LetterTemplate
from src.onboarding.service import render_safe_letter
from src.org.models import Designation, LegalEntity
from src.payroll.exports import build_payslip_pdf_bytes
from src.performance.engine import (
    compute_goal_progress_pct,
    compute_increment_ctc,
    compute_weighted_goal_score,
    default_rating_bands,
    resolve_rating_band,
    validate_cycle_status_transition,
    validate_goal_weightage_budget,
    validate_rating_in_scale,
)
from src.performance.models import (
    AppraisalFeedbackNote,
    AppraisalReview,
    PerformanceCycle,
    PerformanceGoal,
)
from src.performance.schemas import (
    ApplyCompRevisionRequest,
    AppraisalReviewResponse,
    CalibrationDecisionRequest,
    FeedbackNoteCreateRequest,
    FeedbackNoteResponse,
    GoalCreateRequest,
    GoalProgressUpdateRequest,
    GoalResponse,
    ManagerEvaluationSubmitRequest,
    PerformanceCycleCreateRequest,
    PerformanceCycleResponse,
    PerformanceCycleStatusUpdateRequest,
    SelfAssessmentSubmitRequest,
)
from src.workflows.service import cancel_approval_instance, start_approval_instance

ZERO = Decimal("0.00")
TWO_PLACES = Decimal("0.01")


def _has_comp_flag(grants: list[RoleGrantTuple]) -> bool:
    return any("emp.compensation.view" in g.sensitive_flags for g in grants)


async def _resolve_default_entity_id(session: AsyncSession, tenant_id: uuid.UUID) -> uuid.UUID:
    ent = (
        await session.execute(
            select(LegalEntity.id)
            .where(
                LegalEntity.tenant_id == tenant_id,
                LegalEntity.is_default.is_(True),
                LegalEntity.deleted_at.is_(None),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if ent is None:
        raise NotFoundError("Default legal entity not found.")
    return ent


def _to_cycle_response(cycle: PerformanceCycle, enrolled_count: int = 0) -> PerformanceCycleResponse:
    return PerformanceCycleResponse(
        id=cycle.id,
        legal_entity_id=cycle.legal_entity_id,
        code=cycle.code,
        name=cycle.name,
        cycle_type=cycle.cycle_type,
        period_start=cycle.period_start,
        period_end=cycle.period_end,
        self_review_due_date=cycle.self_review_due_date,
        manager_review_due_date=cycle.manager_review_due_date,
        rating_scale_max=cycle.rating_scale_max,
        rating_bands=list(cycle.rating_bands_jsonb or default_rating_bands(cycle.rating_scale_max)),
        status=cycle.status,
        enrolled_count=enrolled_count,
        created_at=cycle.created_at,
    )


def _to_goal_response(
    goal: PerformanceGoal,
    emp: Employee,
    *,
    show_manager_rating: bool,
) -> GoalResponse:
    full_name = f"{emp.first_name} {emp.last_name or ''}".strip()
    return GoalResponse(
        id=goal.id,
        cycle_id=goal.cycle_id,
        employee_id=goal.employee_id,
        emp_code=emp.emp_code,
        emp_name=full_name,
        dept_id=goal.dept_id,
        title=goal.title,
        description=goal.description,
        category=goal.category,
        metric_unit=goal.metric_unit,
        target_value=goal.target_value,
        achieved_value=goal.achieved_value,
        progress_pct=goal.progress_pct,
        weightage=goal.weightage,
        self_rating=goal.self_rating,
        manager_rating=goal.manager_rating if show_manager_rating else None,
        status=goal.status,
        created_at=goal.created_at,
    )


def _to_review_response(
    review: AppraisalReview,
    cycle: PerformanceCycle,
    emp: Employee,
    *,
    is_unreleased_self_view: bool,
    show_comp: bool,
    notes: list[AppraisalFeedbackNote] | None = None,
) -> AppraisalReviewResponse:
    """Serialize AppraisalReview while enforcing pre-release privacy & CTC redaction."""
    full_name = f"{emp.first_name} {emp.last_name or ''}".strip()
    hide_eval = is_unreleased_self_view and review.status != "released"
    allow_comp_fields = (not hide_eval) and (
        show_comp or (is_unreleased_self_view and review.status == "released")
    )

    serialized_notes = (
        []
        if hide_eval
        else [
            FeedbackNoteResponse(
                id=n.id,
                review_id=n.review_id,
                author_membership_id=n.author_membership_id,
                feedback_type=n.feedback_type,
                rating=n.rating,
                strengths=n.strengths,
                improvements=n.improvements,
                created_at=n.created_at,
            )
            for n in (notes or [])
        ]
    )

    return AppraisalReviewResponse(
        id=review.id,
        cycle_id=cycle.id,
        cycle_code=cycle.code,
        cycle_name=cycle.name,
        rating_scale_max=cycle.rating_scale_max,
        employee_id=emp.id,
        emp_code=emp.emp_code,
        emp_name=full_name,
        status=review.status,
        weighted_goal_score=review.weighted_goal_score,
        self_rating=review.self_rating,
        self_achievements=review.self_achievements,
        self_challenges=review.self_challenges,
        self_submitted_at=review.self_submitted_at,
        manager_rating=None if hide_eval else review.manager_rating,
        manager_feedback=None if hide_eval else review.manager_feedback,
        manager_submitted_at=None if hide_eval else review.manager_submitted_at,
        calibrated_rating=None if hide_eval else review.calibrated_rating,
        final_band_code=None if hide_eval else review.final_band_code,
        calibration_notes=None if hide_eval else review.calibration_notes,
        promotion_recommended=False if hide_eval else review.promotion_recommended,
        recommended_designation_id=None if hide_eval else review.recommended_designation_id,
        increment_pct=review.increment_pct if allow_comp_fields else None,
        proposed_annual_ctc=review.proposed_annual_ctc if allow_comp_fields else None,
        comp_effective_from=review.comp_effective_from if allow_comp_fields else None,
        comp_revision_applied=review.comp_revision_applied,
        comp_history_id=review.comp_history_id if allow_comp_fields else None,
        released_at=review.released_at,
        employee_acknowledged_at=review.employee_acknowledged_at,
        feedback_notes=serialized_notes,
    )


async def _recompute_employee_weighted_goal_score(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    cycle_id: uuid.UUID,
    employee_id: uuid.UUID,
    rating_scale_max: int,
) -> Decimal | None:
    goals = (
        await session.execute(
            select(PerformanceGoal).where(
                PerformanceGoal.tenant_id == tenant_id,
                PerformanceGoal.cycle_id == cycle_id,
                PerformanceGoal.employee_id == employee_id,
                PerformanceGoal.status != "cancelled",
                PerformanceGoal.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    pairs: list[tuple[Decimal, Decimal]] = []
    for g in goals:
        effective_score = g.manager_rating if g.manager_rating is not None else g.self_rating
        if effective_score is not None:
            pairs.append((g.weightage, effective_score))
    return compute_weighted_goal_score(pairs, rating_scale_max=rating_scale_max)


# ---------------------------------------------------------------------------
# 1. Performance Review Cycles
# ---------------------------------------------------------------------------
async def list_cycles(
    session: AsyncSession, ctx: TenantContext
) -> list[PerformanceCycleResponse]:
    cycles = (
        await session.execute(
            select(PerformanceCycle)
            .where(
                PerformanceCycle.tenant_id == ctx.tenant_id,
                PerformanceCycle.deleted_at.is_(None),
            )
            .order_by(PerformanceCycle.period_start.desc())
        )
    ).scalars().all()
    if not cycles:
        return []

    counts_rows = (
        await session.execute(
            select(AppraisalReview.cycle_id, func.count(AppraisalReview.id))
            .where(
                AppraisalReview.tenant_id == ctx.tenant_id,
                AppraisalReview.deleted_at.is_(None),
            )
            .group_by(AppraisalReview.cycle_id)
        )
    ).all()
    count_map = {cid: int(cnt) for cid, cnt in counts_rows}
    return [_to_cycle_response(c, enrolled_count=count_map.get(c.id, 0)) for c in cycles]


async def create_cycle(
    session: AsyncSession,
    ctx: TenantContext,
    payload: PerformanceCycleCreateRequest,
) -> PerformanceCycleResponse:
    if payload.period_end < payload.period_start:
        raise ConflictError("period_end must be on or after period_start.", code="INVALID_CYCLE_DATES")

    entity_id = payload.legal_entity_id or await _resolve_default_entity_id(session, ctx.tenant_id)
    grants = await load_actor_grants(session, ctx)
    target = TargetResourceContext(target_entity_id=entity_id)
    if not evaluate_tuple_permission(
        grants,
        actor_membership_id=ctx.membership_id,
        required_permission="performance.cycle.manage",
        target=target,
    ):
        raise ForbiddenError("You do not have permission to configure performance review cycles.")

    norm_code = payload.code.strip().upper()
    dup = (
        await session.execute(
            select(PerformanceCycle.id)
            .where(
                PerformanceCycle.tenant_id == ctx.tenant_id,
                func.upper(PerformanceCycle.code) == norm_code,
                PerformanceCycle.deleted_at.is_(None),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise ConflictError(f"Cycle code '{norm_code}' already exists.", code="DUPLICATE_CYCLE_CODE")

    cycle = PerformanceCycle(
        tenant_id=ctx.tenant_id,
        legal_entity_id=entity_id,
        code=norm_code,
        name=payload.name.strip(),
        cycle_type=payload.cycle_type,
        period_start=payload.period_start,
        period_end=payload.period_end,
        self_review_due_date=payload.self_review_due_date,
        manager_review_due_date=payload.manager_review_due_date,
        rating_scale_max=payload.rating_scale_max,
        rating_bands_jsonb=default_rating_bands(payload.rating_scale_max),
        status="goal_setting" if payload.auto_enroll_active_employees else "draft",
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(cycle)
    await session.flush()

    enrolled = 0
    if payload.auto_enroll_active_employees:
        active_emps = (
            await session.execute(
                select(Employee).where(
                    Employee.tenant_id == ctx.tenant_id,
                    Employee.legal_entity_id == entity_id,
                    Employee.status.in_(("active", "probation")),
                    Employee.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        emp_by_id = {e.id: e for e in active_emps}
        for emp in active_emps:
            mgr_emp = emp_by_id.get(emp.manager_id) if emp.manager_id else None
            session.add(
                AppraisalReview(
                    tenant_id=ctx.tenant_id,
                    cycle_id=cycle.id,
                    employee_id=emp.id,
                    reviewer_membership_id=mgr_emp.membership_id if mgr_emp else None,
                    status="pending_self",
                    created_by=ctx.identity_id,
                    updated_by=ctx.identity_id,
                )
            )
            enrolled += 1
        await session.flush()

    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="performance.cycle.created",
        entity_type="performance_cycle",
        entity_id=cycle.id,
        after_jsonb={"code": cycle.code, "status": cycle.status, "enrolled_count": enrolled},
    )
    return _to_cycle_response(cycle, enrolled_count=enrolled)


async def update_cycle_status(
    session: AsyncSession,
    ctx: TenantContext,
    cycle_id: uuid.UUID,
    payload: PerformanceCycleStatusUpdateRequest,
) -> PerformanceCycleResponse:
    cycle = (
        await session.execute(
            select(PerformanceCycle).where(
                PerformanceCycle.tenant_id == ctx.tenant_id,
                PerformanceCycle.id == cycle_id,
                PerformanceCycle.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if cycle is None:
        raise NotFoundError("Performance cycle not found.")

    grants = await load_actor_grants(session, ctx)
    if not evaluate_tuple_permission(
        grants,
        actor_membership_id=ctx.membership_id,
        required_permission="performance.cycle.manage",
        target=TargetResourceContext(target_entity_id=cycle.legal_entity_id),
    ):
        raise ForbiddenError("You do not have permission to update this performance cycle.")

    next_status = validate_cycle_status_transition(cycle.status, payload.status)
    prev_status = cycle.status
    cycle.status = next_status
    cycle.updated_by = ctx.identity_id
    await session.flush()

    cnt = (
        await session.execute(
            select(func.count(AppraisalReview.id)).where(
                AppraisalReview.tenant_id == ctx.tenant_id,
                AppraisalReview.cycle_id == cycle.id,
                AppraisalReview.deleted_at.is_(None),
            )
        )
    ).scalar_one()

    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="performance.cycle.status_changed",
        entity_type="performance_cycle",
        entity_id=cycle.id,
        before_jsonb={"status": prev_status},
        after_jsonb={"status": next_status},
    )
    return _to_cycle_response(cycle, enrolled_count=int(cnt))


# ---------------------------------------------------------------------------
# 2. Weighted Goals / OKRs & KPIs
# ---------------------------------------------------------------------------
async def list_goals(
    session: AsyncSession,
    ctx: TenantContext,
    *,
    cycle_id: uuid.UUID | None = None,
    employee_id: uuid.UUID | None = None,
) -> list[GoalResponse]:
    grants = await load_actor_grants(session, ctx)
    non_self_grants = [g for g in grants if g.data_scope != DataScope.SELF]
    _actor_emp_id, direct_ids, subtree_ids = await load_actor_reporting_sets(session, ctx)

    stmt = (
        select(PerformanceGoal, Employee)
        .join(
            Employee,
            (Employee.id == PerformanceGoal.employee_id)
            & (Employee.tenant_id == PerformanceGoal.tenant_id),
        )
        .where(
            PerformanceGoal.tenant_id == ctx.tenant_id,
            PerformanceGoal.deleted_at.is_(None),
        )
    )
    if cycle_id is not None:
        stmt = stmt.where(PerformanceGoal.cycle_id == cycle_id)
    if employee_id is not None:
        stmt = stmt.where(PerformanceGoal.employee_id == employee_id)

    rows = (await session.execute(stmt.order_by(PerformanceGoal.created_at.asc()))).all()

    # Preload released status per (cycle_id, employee_id) for self-view manager_rating privacy
    released_pairs: set[tuple[uuid.UUID, uuid.UUID]] = set(
        (
            await session.execute(
                select(AppraisalReview.cycle_id, AppraisalReview.employee_id).where(
                    AppraisalReview.tenant_id == ctx.tenant_id,
                    AppraisalReview.status == "released",
                    AppraisalReview.deleted_at.is_(None),
                )
            )
        ).all()  # type: ignore[arg-type]
    )

    out: list[GoalResponse] = []
    for goal, emp in rows:
        target = build_employee_target_context(
            target_membership_id=emp.membership_id,
            target_entity_id=emp.legal_entity_id,
            target_branch_id=emp.branch_id,
            target_dept_id=emp.dept_id,
            target_emp_id=emp.id,
            direct_report_ids=direct_ids,
            subtree_ids=subtree_ids,
        )
        if not evaluate_tuple_permission(
            grants,
            actor_membership_id=ctx.membership_id,
            required_permission="performance.view",
            target=target,
        ):
            continue
        has_mgr_view = evaluate_tuple_permission(
            non_self_grants,
            actor_membership_id=ctx.membership_id,
            required_permission="performance.view",
            target=target,
        )
        show_mgr_rating = has_mgr_view or ((goal.cycle_id, goal.employee_id) in released_pairs)
        out.append(_to_goal_response(goal, emp, show_manager_rating=show_mgr_rating))
    return out


async def create_goal(
    session: AsyncSession,
    ctx: TenantContext,
    payload: GoalCreateRequest,
) -> GoalResponse:
    cycle = (
        await session.execute(
            select(PerformanceCycle).where(
                PerformanceCycle.tenant_id == ctx.tenant_id,
                PerformanceCycle.id == payload.cycle_id,
                PerformanceCycle.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if cycle is None:
        raise NotFoundError("Performance cycle not found.")
    if cycle.status in {"published", "closed"}:
        raise ConflictError(
            f"Cannot add goals once cycle is '{cycle.status}'.",
            code="CYCLE_GOALS_LOCKED",
        )

    grants = await load_actor_grants(session, ctx)
    non_self_grants = [g for g in grants if g.data_scope != DataScope.SELF]
    actor_emp_id, direct_ids, subtree_ids = await load_actor_reporting_sets(session, ctx)

    target_emp_id = payload.employee_id or actor_emp_id
    if target_emp_id is None:
        raise ForbiddenError("Specify employee_id or ensure your membership is linked to an employee.")

    emp = (
        await session.execute(
            select(Employee).where(
                Employee.tenant_id == ctx.tenant_id,
                Employee.id == target_emp_id,
                Employee.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if emp is None:
        raise NotFoundError("Target employee not found.")

    target = build_employee_target_context(
        target_membership_id=emp.membership_id,
        target_entity_id=emp.legal_entity_id,
        target_branch_id=emp.branch_id,
        target_dept_id=emp.dept_id,
        target_emp_id=emp.id,
        direct_report_ids=direct_ids,
        subtree_ids=subtree_ids,
    )
    is_own_goal = emp.membership_id == ctx.membership_id and any(
        "performance.self" in g.permissions for g in grants
    )
    can_mgr_edit = evaluate_tuple_permission(
        non_self_grants,
        actor_membership_id=ctx.membership_id,
        required_permission="performance.edit",
        target=target,
    )
    if not (is_own_goal or can_mgr_edit):
        raise ForbiddenError("You do not have permission to create KPIs/goals for this employee.")

    existing_weights = list(
        (
            await session.execute(
                select(PerformanceGoal.weightage).where(
                    PerformanceGoal.tenant_id == ctx.tenant_id,
                    PerformanceGoal.cycle_id == cycle.id,
                    PerformanceGoal.employee_id == emp.id,
                    PerformanceGoal.status != "cancelled",
                    PerformanceGoal.deleted_at.is_(None),
                )
            )
        ).scalars().all()
    )
    validate_goal_weightage_budget(existing_weights, payload.weightage)

    goal = PerformanceGoal(
        tenant_id=ctx.tenant_id,
        cycle_id=cycle.id,
        employee_id=emp.id,
        dept_id=payload.dept_id or emp.dept_id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        category=payload.category,
        metric_unit=payload.metric_unit,
        target_value=payload.target_value,
        achieved_value=ZERO,
        progress_pct=ZERO,
        weightage=payload.weightage,
        status="active",
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(goal)

    # Ensure canonical AppraisalReview row exists for (cycle, employee)
    existing_rev = (
        await session.execute(
            select(AppraisalReview.id).where(
                AppraisalReview.tenant_id == ctx.tenant_id,
                AppraisalReview.cycle_id == cycle.id,
                AppraisalReview.employee_id == emp.id,
                AppraisalReview.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if existing_rev is None:
        mgr_member_id: uuid.UUID | None = None
        if emp.manager_id is not None:
            mgr_member_id = (
                await session.execute(
                    select(Employee.membership_id).where(
                        Employee.tenant_id == ctx.tenant_id,
                        Employee.id == emp.manager_id,
                    )
                )
            ).scalar_one_or_none()
        session.add(
            AppraisalReview(
                tenant_id=ctx.tenant_id,
                cycle_id=cycle.id,
                employee_id=emp.id,
                reviewer_membership_id=mgr_member_id,
                status="pending_self",
                created_by=ctx.identity_id,
                updated_by=ctx.identity_id,
            )
        )

    await session.flush()
    return _to_goal_response(goal, emp, show_manager_rating=can_mgr_edit)


async def update_goal_progress(
    session: AsyncSession,
    ctx: TenantContext,
    goal_id: uuid.UUID,
    payload: GoalProgressUpdateRequest,
) -> GoalResponse:
    row = (
        await session.execute(
            select(PerformanceGoal, PerformanceCycle, Employee)
            .join(
                PerformanceCycle,
                (PerformanceCycle.id == PerformanceGoal.cycle_id)
                & (PerformanceCycle.tenant_id == PerformanceGoal.tenant_id),
            )
            .join(
                Employee,
                (Employee.id == PerformanceGoal.employee_id)
                & (Employee.tenant_id == PerformanceGoal.tenant_id),
            )
            .where(
                PerformanceGoal.tenant_id == ctx.tenant_id,
                PerformanceGoal.id == goal_id,
                PerformanceGoal.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError("Performance goal not found.")
    goal, cycle, emp = row
    if cycle.status == "closed":
        raise ConflictError("Performance cycle is closed.", code="CYCLE_ALREADY_CLOSED")

    grants = await load_actor_grants(session, ctx)
    non_self_grants = [g for g in grants if g.data_scope != DataScope.SELF]
    _actor_emp_id, direct_ids, subtree_ids = await load_actor_reporting_sets(session, ctx)
    target = build_employee_target_context(
        target_membership_id=emp.membership_id,
        target_entity_id=emp.legal_entity_id,
        target_branch_id=emp.branch_id,
        target_dept_id=emp.dept_id,
        target_emp_id=emp.id,
        direct_report_ids=direct_ids,
        subtree_ids=subtree_ids,
    )

    is_own = emp.membership_id == ctx.membership_id and any(
        "performance.self" in g.permissions for g in grants
    )
    can_mgr_edit = evaluate_tuple_permission(
        non_self_grants,
        actor_membership_id=ctx.membership_id,
        required_permission="performance.edit",
        target=target,
    )
    if not (is_own or can_mgr_edit):
        raise ForbiddenError("You do not have permission to update this goal.")

    if payload.manager_rating is not None and (not can_mgr_edit or emp.membership_id == ctx.membership_id):
        raise ForbiddenError(
            "Employees cannot set their own manager_rating on a goal.",
            code="SELF_EVALUATION_BLOCKED",
        )

    goal.achieved_value = payload.achieved_value
    goal.progress_pct = compute_goal_progress_pct(payload.achieved_value, goal.target_value)
    if payload.self_rating is not None:
        if not is_own and not can_mgr_edit:
            raise ForbiddenError("Not permitted to set self_rating.")
        goal.self_rating = validate_rating_in_scale(payload.self_rating, cycle.rating_scale_max)
    if payload.manager_rating is not None:
        goal.manager_rating = validate_rating_in_scale(payload.manager_rating, cycle.rating_scale_max)
    if payload.status is not None:
        goal.status = payload.status
    goal.updated_by = ctx.identity_id
    await session.flush()

    # Sync weighted_goal_score onto AppraisalReview if one exists
    rev = (
        await session.execute(
            select(AppraisalReview).where(
                AppraisalReview.tenant_id == ctx.tenant_id,
                AppraisalReview.cycle_id == cycle.id,
                AppraisalReview.employee_id == emp.id,
                AppraisalReview.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if rev is not None:
        rev.weighted_goal_score = await _recompute_employee_weighted_goal_score(
            session,
            tenant_id=ctx.tenant_id,
            cycle_id=cycle.id,
            employee_id=emp.id,
            rating_scale_max=cycle.rating_scale_max,
        )
        await session.flush()

    return _to_goal_response(goal, emp, show_manager_rating=can_mgr_edit)


# ---------------------------------------------------------------------------
# 3. Appraisal Reviews, Calibration, Inbox Hook & Merit Comp Handoff
# ---------------------------------------------------------------------------
async def list_reviews(
    session: AsyncSession,
    ctx: TenantContext,
    *,
    cycle_id: uuid.UUID | None = None,
) -> list[AppraisalReviewResponse]:
    grants = await load_actor_grants(session, ctx)
    non_self_grants = [g for g in grants if g.data_scope != DataScope.SELF]
    show_comp = _has_comp_flag(grants)
    _actor_emp_id, direct_ids, subtree_ids = await load_actor_reporting_sets(session, ctx)

    stmt = (
        select(AppraisalReview, PerformanceCycle, Employee)
        .join(
            PerformanceCycle,
            (PerformanceCycle.id == AppraisalReview.cycle_id)
            & (PerformanceCycle.tenant_id == AppraisalReview.tenant_id),
        )
        .join(
            Employee,
            (Employee.id == AppraisalReview.employee_id)
            & (Employee.tenant_id == AppraisalReview.tenant_id),
        )
        .where(
            AppraisalReview.tenant_id == ctx.tenant_id,
            AppraisalReview.deleted_at.is_(None),
        )
    )
    if cycle_id is not None:
        stmt = stmt.where(AppraisalReview.cycle_id == cycle_id)

    rows = (await session.execute(stmt.order_by(AppraisalReview.updated_at.desc()))).all()
    review_ids = [r.id for r, _c, _e in rows]
    notes_by_review: dict[uuid.UUID, list[AppraisalFeedbackNote]] = {}
    if review_ids:
        all_notes = (
            await session.execute(
                select(AppraisalFeedbackNote).where(
                    AppraisalFeedbackNote.tenant_id == ctx.tenant_id,
                    AppraisalFeedbackNote.review_id.in_(review_ids),
                    AppraisalFeedbackNote.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        for n in all_notes:
            notes_by_review.setdefault(n.review_id, []).append(n)

    out: list[AppraisalReviewResponse] = []
    for rev, cycle, emp in rows:
        target = build_employee_target_context(
            target_membership_id=emp.membership_id,
            target_entity_id=emp.legal_entity_id,
            target_branch_id=emp.branch_id,
            target_dept_id=emp.dept_id,
            target_emp_id=emp.id,
            direct_report_ids=direct_ids,
            subtree_ids=subtree_ids,
        )
        if not evaluate_tuple_permission(
            grants,
            actor_membership_id=ctx.membership_id,
            required_permission="performance.view",
            target=target,
        ):
            continue
        has_non_self_view = evaluate_tuple_permission(
            non_self_grants,
            actor_membership_id=ctx.membership_id,
            required_permission="performance.view",
            target=target,
        )
        is_self_only = (emp.membership_id == ctx.membership_id) and not has_non_self_view
        out.append(
            _to_review_response(
                rev,
                cycle,
                emp,
                is_unreleased_self_view=is_self_only,
                show_comp=show_comp and has_non_self_view,
                notes=notes_by_review.get(rev.id, []),
            )
        )
    return out


async def submit_self_assessment(
    session: AsyncSession,
    ctx: TenantContext,
    review_id: uuid.UUID,
    payload: SelfAssessmentSubmitRequest,
) -> AppraisalReviewResponse:
    row = (
        await session.execute(
            select(AppraisalReview, PerformanceCycle, Employee)
            .join(
                PerformanceCycle,
                (PerformanceCycle.id == AppraisalReview.cycle_id)
                & (PerformanceCycle.tenant_id == AppraisalReview.tenant_id),
            )
            .join(
                Employee,
                (Employee.id == AppraisalReview.employee_id)
                & (Employee.tenant_id == AppraisalReview.tenant_id),
            )
            .where(
                AppraisalReview.tenant_id == ctx.tenant_id,
                AppraisalReview.id == review_id,
                AppraisalReview.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError("Appraisal review not found.")
    rev, cycle, emp = row

    if emp.membership_id != ctx.membership_id:
        raise ForbiddenError("Only the employee may submit their own self-assessment.")
    if cycle.status in {"published", "closed"} or rev.status in {"calibrated", "released"}:
        raise ConflictError(
            "Self-assessment window is closed for this appraisal.",
            code="SELF_ASSESSMENT_LOCKED",
        )

    checked_rating = validate_rating_in_scale(payload.self_rating, cycle.rating_scale_max)
    rev.self_rating = checked_rating
    rev.self_achievements = payload.self_achievements.strip()
    rev.self_challenges = payload.self_challenges.strip() if payload.self_challenges else None
    rev.self_submitted_at = datetime.now(UTC)
    rev.weighted_goal_score = await _recompute_employee_weighted_goal_score(
        session,
        tenant_id=ctx.tenant_id,
        cycle_id=cycle.id,
        employee_id=emp.id,
        rating_scale_max=cycle.rating_scale_max,
    )
    rev.status = "pending_manager"
    rev.updated_by = ctx.identity_id

    candidate_approvers: list[uuid.UUID | None] = []
    if emp.manager_id is not None:
        mgr_member = (
            await session.execute(
                select(Employee.membership_id).where(
                    Employee.tenant_id == ctx.tenant_id,
                    Employee.id == emp.manager_id,
                    Employee.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if mgr_member is not None:
            rev.reviewer_membership_id = mgr_member
            candidate_approvers.append(mgr_member)

    await start_approval_instance(
        session=session,
        tenant_id=ctx.tenant_id,
        entity_type="appraisal_review",
        entity_id=rev.id,
        requester_membership_id=ctx.membership_id,
        candidate_approvers=candidate_approvers,
        context_payload={"cycle_code": cycle.code, "self_rating": str(checked_rating)},
    )
    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="performance.self_assessment.submitted",
        entity_type="appraisal_review",
        entity_id=rev.id,
        after_jsonb={"self_rating": str(checked_rating)},
    )
    await session.flush()
    return _to_review_response(
        rev,
        cycle,
        emp,
        is_unreleased_self_view=True,
        show_comp=False,
    )


async def submit_manager_evaluation(
    session: AsyncSession,
    ctx: TenantContext,
    review_id: uuid.UUID,
    payload: ManagerEvaluationSubmitRequest,
) -> AppraisalReviewResponse:
    row = (
        await session.execute(
            select(AppraisalReview, PerformanceCycle, Employee)
            .join(
                PerformanceCycle,
                (PerformanceCycle.id == AppraisalReview.cycle_id)
                & (PerformanceCycle.tenant_id == AppraisalReview.tenant_id),
            )
            .join(
                Employee,
                (Employee.id == AppraisalReview.employee_id)
                & (Employee.tenant_id == AppraisalReview.tenant_id),
            )
            .where(
                AppraisalReview.tenant_id == ctx.tenant_id,
                AppraisalReview.id == review_id,
                AppraisalReview.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError("Appraisal review not found.")
    rev, cycle, emp = row

    if emp.membership_id == ctx.membership_id:
        raise ForbiddenError(
            "Self-evaluation as reporting manager is strictly prohibited.",
            code="SELF_EVALUATION_BLOCKED",
        )
    if rev.status == "released":
        raise ConflictError("Released appraisals cannot be overwritten.", code="APPRAISAL_RELEASED")

    grants = await load_actor_grants(session, ctx)
    non_self_grants = [g for g in grants if g.data_scope != DataScope.SELF]
    _actor_emp_id, direct_ids, subtree_ids = await load_actor_reporting_sets(session, ctx)
    target = build_employee_target_context(
        target_membership_id=emp.membership_id,
        target_entity_id=emp.legal_entity_id,
        target_branch_id=emp.branch_id,
        target_dept_id=emp.dept_id,
        target_emp_id=emp.id,
        direct_report_ids=direct_ids,
        subtree_ids=subtree_ids,
    )
    can_eval = evaluate_tuple_permission(
        non_self_grants,
        actor_membership_id=ctx.membership_id,
        required_permission="performance.edit",
        target=target,
    ) or evaluate_tuple_permission(
        non_self_grants,
        actor_membership_id=ctx.membership_id,
        required_permission="performance.approve",
        target=target,
    )
    if not can_eval:
        raise ForbiddenError("You do not have manager evaluation scope for this employee.")

    checked_rating = validate_rating_in_scale(payload.manager_rating, cycle.rating_scale_max)
    rev.reviewer_membership_id = ctx.membership_id
    rev.manager_rating = checked_rating
    rev.manager_feedback = payload.manager_feedback.strip()
    rev.manager_submitted_at = datetime.now(UTC)
    rev.promotion_recommended = payload.promotion_recommended
    rev.recommended_designation_id = payload.recommended_designation_id
    if payload.increment_pct is not None:
        rev.increment_pct = payload.increment_pct.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    rev.weighted_goal_score = await _recompute_employee_weighted_goal_score(
        session,
        tenant_id=ctx.tenant_id,
        cycle_id=cycle.id,
        employee_id=emp.id,
        rating_scale_max=cycle.rating_scale_max,
    )
    rev.status = "pending_calibration"
    rev.updated_by = ctx.identity_id

    await cancel_approval_instance(
        session=session,
        tenant_id=ctx.tenant_id,
        entity_type="appraisal_review",
        entity_id=rev.id,
    )
    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="performance.manager_evaluation.submitted",
        entity_type="appraisal_review",
        entity_id=rev.id,
        after_jsonb={
            "manager_rating": str(checked_rating),
            "promotion_recommended": payload.promotion_recommended,
        },
    )
    await session.flush()
    return _to_review_response(
        rev,
        cycle,
        emp,
        is_unreleased_self_view=False,
        show_comp=_has_comp_flag(non_self_grants),
    )


async def add_feedback_note(
    session: AsyncSession,
    ctx: TenantContext,
    review_id: uuid.UUID,
    payload: FeedbackNoteCreateRequest,
) -> FeedbackNoteResponse:
    row = (
        await session.execute(
            select(AppraisalReview, PerformanceCycle, Employee)
            .join(
                PerformanceCycle,
                (PerformanceCycle.id == AppraisalReview.cycle_id)
                & (PerformanceCycle.tenant_id == AppraisalReview.tenant_id),
            )
            .join(
                Employee,
                (Employee.id == AppraisalReview.employee_id)
                & (Employee.tenant_id == AppraisalReview.tenant_id),
            )
            .where(
                AppraisalReview.tenant_id == ctx.tenant_id,
                AppraisalReview.id == review_id,
                AppraisalReview.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError("Appraisal review not found.")
    rev, cycle, emp = row

    if emp.membership_id == ctx.membership_id:
        raise ForbiddenError("Cannot submit peer/team-lead feedback on your own appraisal.")

    grants = await load_actor_grants(session, ctx)
    non_self_grants = [g for g in grants if g.data_scope != DataScope.SELF]
    _actor_emp_id, direct_ids, subtree_ids = await load_actor_reporting_sets(session, ctx)
    target = build_employee_target_context(
        target_membership_id=emp.membership_id,
        target_entity_id=emp.legal_entity_id,
        target_branch_id=emp.branch_id,
        target_dept_id=emp.dept_id,
        target_emp_id=emp.id,
        direct_report_ids=direct_ids,
        subtree_ids=subtree_ids,
    )
    allowed = any(
        evaluate_tuple_permission(
            non_self_grants,
            actor_membership_id=ctx.membership_id,
            required_permission=perm,
            target=target,
        )
        for perm in ("performance.feedback", "performance.edit", "performance.approve")
    )
    if not allowed:
        raise ForbiddenError("You do not have feedback scope for this employee.")

    checked_rating = (
        validate_rating_in_scale(payload.rating, cycle.rating_scale_max)
        if payload.rating is not None
        else None
    )
    existing = (
        await session.execute(
            select(AppraisalFeedbackNote).where(
                AppraisalFeedbackNote.tenant_id == ctx.tenant_id,
                AppraisalFeedbackNote.review_id == rev.id,
                AppraisalFeedbackNote.author_membership_id == ctx.membership_id,
                AppraisalFeedbackNote.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()

    if existing is not None:
        existing.feedback_type = payload.feedback_type
        existing.rating = checked_rating
        existing.strengths = payload.strengths.strip()
        existing.improvements = payload.improvements.strip() if payload.improvements else None
        existing.updated_by = ctx.identity_id
        note = existing
    else:
        note = AppraisalFeedbackNote(
            tenant_id=ctx.tenant_id,
            review_id=rev.id,
            author_membership_id=ctx.membership_id,
            feedback_type=payload.feedback_type,
            rating=checked_rating,
            strengths=payload.strengths.strip(),
            improvements=payload.improvements.strip() if payload.improvements else None,
            created_by=ctx.identity_id,
            updated_by=ctx.identity_id,
        )
        session.add(note)
    await session.flush()

    return FeedbackNoteResponse(
        id=note.id,
        review_id=note.review_id,
        author_membership_id=note.author_membership_id,
        feedback_type=note.feedback_type,
        rating=note.rating,
        strengths=note.strengths,
        improvements=note.improvements,
        created_at=note.created_at,
    )


async def calibrate_and_release_review(
    session: AsyncSession,
    ctx: TenantContext,
    review_id: uuid.UUID,
    payload: CalibrationDecisionRequest,
) -> AppraisalReviewResponse:
    row = (
        await session.execute(
            select(AppraisalReview, PerformanceCycle, Employee)
            .join(
                PerformanceCycle,
                (PerformanceCycle.id == AppraisalReview.cycle_id)
                & (PerformanceCycle.tenant_id == AppraisalReview.tenant_id),
            )
            .join(
                Employee,
                (Employee.id == AppraisalReview.employee_id)
                & (Employee.tenant_id == AppraisalReview.tenant_id),
            )
            .where(
                AppraisalReview.tenant_id == ctx.tenant_id,
                AppraisalReview.id == review_id,
                AppraisalReview.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError("Appraisal review not found.")
    rev, cycle, emp = row

    if emp.membership_id == ctx.membership_id:
        raise ForbiddenError(
            "Self-calibration is strictly prohibited.",
            code="SELF_CALIBRATION_BLOCKED",
        )

    grants = await load_actor_grants(session, ctx)
    non_self_grants = [g for g in grants if g.data_scope != DataScope.SELF]
    _actor_emp_id, direct_ids, subtree_ids = await load_actor_reporting_sets(session, ctx)
    target = build_employee_target_context(
        target_membership_id=emp.membership_id,
        target_entity_id=emp.legal_entity_id,
        target_branch_id=emp.branch_id,
        target_dept_id=emp.dept_id,
        target_emp_id=emp.id,
        direct_report_ids=direct_ids,
        subtree_ids=subtree_ids,
    )
    if not evaluate_tuple_permission(
        non_self_grants,
        actor_membership_id=ctx.membership_id,
        required_permission="performance.approve",
        target=target,
    ):
        raise ForbiddenError("You do not have calibration approval scope for this employee.")

    show_comp = _has_comp_flag(non_self_grants)
    if (payload.increment_pct is not None or payload.proposed_annual_ctc is not None) and not show_comp:
        raise ForbiddenError(
            "Setting proposed compensation or increment % requires emp.compensation.view."
        )

    checked_rating = validate_rating_in_scale(payload.calibrated_rating, cycle.rating_scale_max)
    band_code = resolve_rating_band(
        checked_rating,
        rating_bands=list(cycle.rating_bands_jsonb or []),
        rating_scale_max=cycle.rating_scale_max,
    )

    rev.calibrator_membership_id = ctx.membership_id
    rev.calibrated_rating = checked_rating
    rev.final_band_code = band_code
    rev.calibration_notes = payload.calibration_notes.strip() if payload.calibration_notes else None
    rev.promotion_recommended = payload.promotion_recommended
    rev.recommended_designation_id = payload.recommended_designation_id

    if payload.increment_pct is not None or payload.proposed_annual_ctc is not None:
        current_comp = (
            await session.execute(
                select(EmployeeCompHistory)
                .where(
                    EmployeeCompHistory.tenant_id == ctx.tenant_id,
                    EmployeeCompHistory.employee_id == emp.id,
                )
                .order_by(EmployeeCompHistory.effective_from.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if current_comp is not None:
            pct, prop_ctc = compute_increment_ctc(
                current_comp.annual_ctc,
                increment_pct=payload.increment_pct,
                proposed_annual_ctc=payload.proposed_annual_ctc,
            )
            rev.increment_pct = pct
            rev.proposed_annual_ctc = prop_ctc
        else:
            rev.increment_pct = payload.increment_pct
            rev.proposed_annual_ctc = payload.proposed_annual_ctc
        rev.comp_effective_from = payload.comp_effective_from

    if payload.release_to_employee:
        rev.status = "released"
        rev.released_at = datetime.now(UTC)
        if emp.membership_id is not None:
            await dispatch_notification(
                session=session,
                tenant_id=ctx.tenant_id,
                recipient_membership_id=emp.membership_id,
                event_type="performance.appraisal.released",
                title=f"Appraisal Released: {cycle.name}",
                body=f"Your final calibrated rating ({checked_rating} / {cycle.rating_scale_max}) is ready.",
            )
    else:
        rev.status = "calibrated"

    rev.updated_by = ctx.identity_id
    await cancel_approval_instance(
        session=session,
        tenant_id=ctx.tenant_id,
        entity_type="appraisal_review",
        entity_id=rev.id,
    )
    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action=f"performance.appraisal.{rev.status}",
        entity_type="appraisal_review",
        entity_id=rev.id,
        after_jsonb={"calibrated_rating": str(checked_rating), "band": band_code},
    )
    await session.flush()
    return _to_review_response(
        rev,
        cycle,
        emp,
        is_unreleased_self_view=False,
        show_comp=show_comp,
    )


async def finalize_appraisal_inbox_decision(
    *,
    session: AsyncSession,
    ctx: TenantContext,
    review_id: uuid.UUID,
    approved: bool,
) -> None:
    """Unified Task Inbox callback when manager acts directly from /inbox."""
    rev = (
        await session.execute(
            select(AppraisalReview).where(
                AppraisalReview.tenant_id == ctx.tenant_id,
                AppraisalReview.id == review_id,
                AppraisalReview.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if rev is None or rev.status != "pending_manager":
        return
    if approved:
        rev.reviewer_membership_id = ctx.membership_id
        if rev.manager_rating is None:
            rev.manager_rating = rev.weighted_goal_score or rev.self_rating
        rev.manager_submitted_at = datetime.now(UTC)
        rev.status = "pending_calibration"
    else:
        rev.status = "pending_self"
    rev.updated_by = ctx.identity_id


async def apply_merit_compensation_handoff(
    session: AsyncSession,
    ctx: TenantContext,
    review_id: uuid.UUID,
    payload: ApplyCompRevisionRequest,
) -> AppraisalReviewResponse:
    """Create effective-dated EmployeeCompHistory (+ optional promotion JobHistory) from appraisal."""
    row = (
        await session.execute(
            select(AppraisalReview, PerformanceCycle, Employee)
            .join(
                PerformanceCycle,
                (PerformanceCycle.id == AppraisalReview.cycle_id)
                & (PerformanceCycle.tenant_id == AppraisalReview.tenant_id),
            )
            .join(
                Employee,
                (Employee.id == AppraisalReview.employee_id)
                & (Employee.tenant_id == AppraisalReview.tenant_id),
            )
            .where(
                AppraisalReview.tenant_id == ctx.tenant_id,
                AppraisalReview.id == review_id,
                AppraisalReview.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError("Appraisal review not found.")
    rev, cycle, emp = row

    if emp.membership_id == ctx.membership_id:
        raise ForbiddenError("Self-approval of compensation revision is prohibited.")
    if rev.comp_revision_applied:
        raise ConflictError(
            "Compensation revision has already been applied for this appraisal.",
            code="COMP_REVISION_ALREADY_APPLIED",
        )
    if rev.status not in {"calibrated", "released"}:
        raise ConflictError(
            "Appraisal must be calibrated before applying a merit compensation revision.",
            code="APPRAISAL_NOT_CALIBRATED",
        )

    grants = [g for g in await load_actor_grants(session, ctx) if g.data_scope != DataScope.SELF]
    _actor_emp_id, direct_ids, subtree_ids = await load_actor_reporting_sets(session, ctx)
    target = build_employee_target_context(
        target_membership_id=emp.membership_id,
        target_entity_id=emp.legal_entity_id,
        target_branch_id=emp.branch_id,
        target_dept_id=emp.dept_id,
        target_emp_id=emp.id,
        direct_report_ids=direct_ids,
        subtree_ids=subtree_ids,
    )
    can_apply = evaluate_tuple_permission(
        grants,
        actor_membership_id=ctx.membership_id,
        required_permission="emp.compensation.create",
        required_sensitive_flag="emp.compensation.view",
        target=target,
    ) and evaluate_tuple_permission(
        grants,
        actor_membership_id=ctx.membership_id,
        required_permission="performance.approve",
        target=target,
    )
    if not can_apply:
        raise ForbiddenError(
            "Requires both performance.approve and emp.compensation.create (+ emp.compensation.view)."
        )

    existing_comps = (
        await session.execute(
            select(EmployeeCompHistory)
            .where(
                EmployeeCompHistory.tenant_id == ctx.tenant_id,
                EmployeeCompHistory.employee_id == emp.id,
            )
            .order_by(EmployeeCompHistory.effective_from.desc())
        )
    ).scalars().all()
    if not existing_comps:
        raise ConflictError(
            "Employee has no baseline EmployeeCompHistory to compute an increment from.",
            code="BASELINE_COMP_MISSING",
        )
    latest_comp = existing_comps[0]

    inc_pct = payload.increment_pct if payload.increment_pct is not None else rev.increment_pct
    prop_ctc = (
        payload.proposed_annual_ctc
        if payload.proposed_annual_ctc is not None
        else rev.proposed_annual_ctc
    )
    resolved_pct, resolved_ctc = compute_increment_ctc(
        latest_comp.annual_ctc,
        increment_pct=inc_pct,
        proposed_annual_ctc=prop_ctc,
    )

    prior_close = validate_non_overlapping_effective_date(
        [(c.effective_from, c.effective_to) for c in existing_comps],
        payload.effective_from,
    )
    for c in existing_comps:
        if c.effective_to is None:
            c.effective_to = prior_close
            c.updated_by = ctx.identity_id

    ratio = resolved_ctc / latest_comp.annual_ctc
    scaled_components = {
        str(k): str(
            (Decimal(str(v)) * ratio).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        )
        for k, v in (latest_comp.components_jsonb or {}).items()
    }
    monthly_gross = (resolved_ctc / Decimal("12")).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    is_backdated = payload.effective_from < date.today().replace(day=1)

    new_comp = EmployeeCompHistory(
        tenant_id=ctx.tenant_id,
        employee_id=emp.id,
        salary_structure_id=latest_comp.salary_structure_id,
        effective_from=payload.effective_from,
        effective_to=None,
        annual_ctc=resolved_ctc,
        monthly_gross=monthly_gross,
        components_jsonb=scaled_components,
        revision_reason=f"appraisal:{cycle.code}",
        arrears_processed=not is_backdated,
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(new_comp)
    await session.flush()

    if (
        payload.apply_promotion_job_change
        and rev.promotion_recommended
        and rev.recommended_designation_id is not None
        and rev.recommended_designation_id != emp.designation_id
    ):
        existing_jobs = (
            await session.execute(
                select(EmployeeJobHistory).where(
                    EmployeeJobHistory.tenant_id == ctx.tenant_id,
                    EmployeeJobHistory.employee_id == emp.id,
                )
            )
        ).scalars().all()
        job_prior_close = validate_non_overlapping_effective_date(
            [(j.effective_from, j.effective_to) for j in existing_jobs],
            payload.effective_from,
        )
        for j in existing_jobs:
            if j.effective_to is None:
                j.effective_to = job_prior_close
                j.updated_by = ctx.identity_id
        session.add(
            EmployeeJobHistory(
                tenant_id=ctx.tenant_id,
                employee_id=emp.id,
                effective_from=payload.effective_from,
                effective_to=None,
                branch_id=emp.branch_id,
                dept_id=emp.dept_id,
                designation_id=rev.recommended_designation_id,
                grade_id=emp.grade_id,
                manager_id=emp.manager_id,
                pay_group_id=emp.pay_group_id,
                change_reason="promotion",
                created_by=ctx.identity_id,
                updated_by=ctx.identity_id,
            )
        )
        emp.designation_id = rev.recommended_designation_id
        emp.updated_by = ctx.identity_id

    rev.increment_pct = resolved_pct
    rev.proposed_annual_ctc = resolved_ctc
    rev.comp_effective_from = payload.effective_from
    rev.comp_revision_applied = True
    rev.comp_history_id = new_comp.id
    rev.updated_by = ctx.identity_id

    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="performance.comp_revision.applied",
        entity_type="appraisal_review",
        entity_id=rev.id,
        after_jsonb={
            "comp_history_id": str(new_comp.id),
            "effective_from": payload.effective_from.isoformat(),
            "is_backdated": is_backdated,
        },
    )
    await session.flush()
    return _to_review_response(
        rev,
        cycle,
        emp,
        is_unreleased_self_view=False,
        show_comp=True,
    )


async def acknowledge_released_review(
    session: AsyncSession,
    ctx: TenantContext,
    review_id: uuid.UUID,
) -> AppraisalReviewResponse:
    row = (
        await session.execute(
            select(AppraisalReview, PerformanceCycle, Employee)
            .join(
                PerformanceCycle,
                (PerformanceCycle.id == AppraisalReview.cycle_id)
                & (PerformanceCycle.tenant_id == AppraisalReview.tenant_id),
            )
            .join(
                Employee,
                (Employee.id == AppraisalReview.employee_id)
                & (Employee.tenant_id == AppraisalReview.tenant_id),
            )
            .where(
                AppraisalReview.tenant_id == ctx.tenant_id,
                AppraisalReview.id == review_id,
                AppraisalReview.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError("Appraisal review not found.")
    rev, cycle, emp = row
    if emp.membership_id != ctx.membership_id:
        raise ForbiddenError("Only the reviewed employee can acknowledge their appraisal.")
    if rev.status != "released":
        raise ConflictError(
            "Appraisal has not been released to employee yet.",
            code="APPRAISAL_NOT_RELEASED",
        )
    if rev.employee_acknowledged_at is None:
        rev.employee_acknowledged_at = datetime.now(UTC)
        rev.updated_by = ctx.identity_id
        await session.flush()
    return _to_review_response(
        rev,
        cycle,
        emp,
        is_unreleased_self_view=True,
        show_comp=True,
    )


async def generate_appraisal_letter_pdf(
    session: AsyncSession,
    ctx: TenantContext,
    review_id: uuid.UUID,
) -> bytes:
    row = (
        await session.execute(
            select(AppraisalReview, PerformanceCycle, Employee)
            .join(
                PerformanceCycle,
                (PerformanceCycle.id == AppraisalReview.cycle_id)
                & (PerformanceCycle.tenant_id == AppraisalReview.tenant_id),
            )
            .join(
                Employee,
                (Employee.id == AppraisalReview.employee_id)
                & (Employee.tenant_id == AppraisalReview.tenant_id),
            )
            .where(
                AppraisalReview.tenant_id == ctx.tenant_id,
                AppraisalReview.id == review_id,
                AppraisalReview.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError("Appraisal review not found.")
    rev, cycle, emp = row

    grants = await load_actor_grants(session, ctx)
    non_self_grants = [g for g in grants if g.data_scope != DataScope.SELF]
    _actor_emp_id, direct_ids, subtree_ids = await load_actor_reporting_sets(session, ctx)
    target = build_employee_target_context(
        target_membership_id=emp.membership_id,
        target_entity_id=emp.legal_entity_id,
        target_branch_id=emp.branch_id,
        target_dept_id=emp.dept_id,
        target_emp_id=emp.id,
        direct_report_ids=direct_ids,
        subtree_ids=subtree_ids,
    )
    is_released_self = emp.membership_id == ctx.membership_id and rev.status == "released"
    can_hr_comp_view = evaluate_tuple_permission(
        non_self_grants,
        actor_membership_id=ctx.membership_id,
        required_permission="performance.view",
        required_sensitive_flag="emp.compensation.view",
        target=target,
    )
    if not (is_released_self or can_hr_comp_view):
        raise ForbiddenError(
            "Appraisal Letter PDF requires released self-access or scoped emp.compensation.view."
        )
    if rev.status not in {"calibrated", "released"}:
        raise ConflictError(
            "Appraisal Letter PDF can only be generated after calibration.",
            code="APPRAISAL_NOT_CALIBRATED",
        )

    entity = (
        await session.execute(
            select(LegalEntity).where(
                LegalEntity.tenant_id == ctx.tenant_id,
                LegalEntity.id == emp.legal_entity_id,
            )
        )
    ).scalar_one()
    desig = (
        await session.execute(
            select(Designation).where(
                Designation.tenant_id == ctx.tenant_id,
                Designation.id == (rev.recommended_designation_id or emp.designation_id),
            )
        )
    ).scalar_one_or_none()

    tpl = (
        await session.execute(
            select(LetterTemplate)
            .where(
                LetterTemplate.tenant_id == ctx.tenant_id,
                LetterTemplate.legal_entity_id == entity.id,
                LetterTemplate.template_code == "appraisal",
                LetterTemplate.deleted_at.is_(None),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    tpl_body = (
        tpl.body_template
        if tpl
        else (
            "Dear {{employee_name}}, Following the {{cycle_name}} appraisal cycle at "
            "{{company_name}}, your calibrated rating is {{final_rating}} ({{final_band}}). "
            "Designation: {{designation}}. Revised Annual CTC: INR {{revised_ctc}} "
            "effective {{effective_from}}."
        )
    )
    full_name = f"{emp.first_name} {emp.last_name or ''}".strip()
    ctc_str = f"{rev.proposed_annual_ctc:.2f}" if rev.proposed_annual_ctc is not None else "Unchanged"
    eff_str = (
        rev.comp_effective_from.isoformat()
        if rev.comp_effective_from is not None
        else cycle.period_end.isoformat()
    )
    rendered = render_safe_letter(
        tpl_body,
        {
            "employee_name": full_name,
            "cycle_name": cycle.name,
            "company_name": entity.name,
            "final_rating": str(rev.calibrated_rating or "—"),
            "final_band": (rev.final_band_code or "meets_expectations").replace("_", " ").title(),
            "designation": desig.name if desig else "Current Role",
            "revised_ctc": ctc_str,
            "effective_from": eff_str,
        },
    )

    pseudo_snapshot = {
        "watermark": f"APPRAISAL LETTER | {cycle.code}",
        "pay_year": cycle.period_end.year,
        "pay_month": cycle.period_end.month,
        "emp_name": full_name,
        "emp_code": emp.emp_code,
        "state_code": (rev.final_band_code or "calibrated").upper(),
        "segment_start": cycle.period_start.isoformat(),
        "segment_end": cycle.period_end.isoformat(),
        "paid_days": "0",
        "lop_days": "0",
        "denominator_days": "0",
        "gross_pay": f"{rev.proposed_annual_ctc:.2f}" if rev.proposed_annual_ctc else "0.00",
        "total_deductions": "0.00",
        "net_pay": f"{rev.proposed_annual_ctc:.2f}" if rev.proposed_annual_ctc else "0.00",
        "tax_regime": f"Rating {rev.calibrated_rating}/{cycle.rating_scale_max}",
        "lines": [
            {"name": rendered[i : i + 38], "category": "APPRAISAL", "amount": "-"}
            for i in range(0, len(rendered), 38)
        ],
    }
    return build_payslip_pdf_bytes(pseudo_snapshot, company_name=entity.name)
