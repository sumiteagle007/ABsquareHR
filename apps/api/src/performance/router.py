"""FastAPI router for Version 2 Core Performance Management (REQ-PMS-001..003, ST-802)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.identity.dependencies import (
    get_tenant_db,
    require_any_permission,
    require_permission,
)
from src.performance import service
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

router = APIRouter(prefix="/performance", tags=["Performance Management (Version 2)"])


# ---------------------------------------------------------------------------
# 1. Performance Review Cycles
# ---------------------------------------------------------------------------
@router.get("/cycles", response_model=list[PerformanceCycleResponse])
async def get_cycles(
    ctx: TenantContext = Depends(
        require_any_permission("performance.view", "performance.cycle.manage")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[PerformanceCycleResponse]:
    return await service.list_cycles(session, ctx)


@router.post(
    "/cycles",
    response_model=PerformanceCycleResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_performance_cycle(
    payload: PerformanceCycleCreateRequest,
    ctx: TenantContext = Depends(require_permission("performance.cycle.manage")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PerformanceCycleResponse:
    return await service.create_cycle(session, ctx, payload)


@router.post("/cycles/{cycle_id}/status", response_model=PerformanceCycleResponse)
async def change_cycle_status(
    cycle_id: uuid.UUID,
    payload: PerformanceCycleStatusUpdateRequest,
    ctx: TenantContext = Depends(require_permission("performance.cycle.manage")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PerformanceCycleResponse:
    return await service.update_cycle_status(session, ctx, cycle_id, payload)


# ---------------------------------------------------------------------------
# 2. Weighted Goals / OKRs & KPIs
# ---------------------------------------------------------------------------
@router.get("/goals", response_model=list[GoalResponse])
async def get_goals(
    cycle_id: uuid.UUID | None = Query(default=None),
    employee_id: uuid.UUID | None = Query(default=None),
    ctx: TenantContext = Depends(require_permission("performance.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[GoalResponse]:
    return await service.list_goals(
        session, ctx, cycle_id=cycle_id, employee_id=employee_id
    )


@router.post("/goals", response_model=GoalResponse, status_code=status.HTTP_201_CREATED)
async def create_employee_goal(
    payload: GoalCreateRequest,
    ctx: TenantContext = Depends(
        require_any_permission("performance.self", "performance.edit")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> GoalResponse:
    return await service.create_goal(session, ctx, payload)


@router.post("/goals/{goal_id}/progress", response_model=GoalResponse)
async def update_employee_goal_progress(
    goal_id: uuid.UUID,
    payload: GoalProgressUpdateRequest,
    ctx: TenantContext = Depends(
        require_any_permission("performance.self", "performance.edit")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> GoalResponse:
    return await service.update_goal_progress(session, ctx, goal_id, payload)


# ---------------------------------------------------------------------------
# 3. Appraisal Reviews, Calibration, Increment Handoff & Appraisal Letter PDF
# ---------------------------------------------------------------------------
@router.get("/reviews", response_model=list[AppraisalReviewResponse])
async def get_reviews(
    cycle_id: uuid.UUID | None = Query(default=None),
    ctx: TenantContext = Depends(require_permission("performance.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[AppraisalReviewResponse]:
    return await service.list_reviews(session, ctx, cycle_id=cycle_id)


@router.post(
    "/reviews/{review_id}/self-assessment",
    response_model=AppraisalReviewResponse,
)
async def submit_self_review(
    review_id: uuid.UUID,
    payload: SelfAssessmentSubmitRequest,
    ctx: TenantContext = Depends(require_permission("performance.self")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> AppraisalReviewResponse:
    return await service.submit_self_assessment(session, ctx, review_id, payload)


@router.post(
    "/reviews/{review_id}/manager-evaluation",
    response_model=AppraisalReviewResponse,
)
async def submit_manager_review(
    review_id: uuid.UUID,
    payload: ManagerEvaluationSubmitRequest,
    ctx: TenantContext = Depends(
        require_any_permission("performance.edit", "performance.approve")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> AppraisalReviewResponse:
    return await service.submit_manager_evaluation(session, ctx, review_id, payload)


@router.post(
    "/reviews/{review_id}/feedback",
    response_model=FeedbackNoteResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_feedback_note(
    review_id: uuid.UUID,
    payload: FeedbackNoteCreateRequest,
    ctx: TenantContext = Depends(
        require_any_permission(
            "performance.feedback", "performance.edit", "performance.approve"
        )
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> FeedbackNoteResponse:
    return await service.add_feedback_note(session, ctx, review_id, payload)


@router.post(
    "/reviews/{review_id}/calibrate",
    response_model=AppraisalReviewResponse,
)
async def calibrate_review(
    review_id: uuid.UUID,
    payload: CalibrationDecisionRequest,
    ctx: TenantContext = Depends(require_permission("performance.approve")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> AppraisalReviewResponse:
    return await service.calibrate_and_release_review(session, ctx, review_id, payload)


@router.post(
    "/reviews/{review_id}/apply-comp-revision",
    response_model=AppraisalReviewResponse,
)
async def apply_comp_handoff(
    review_id: uuid.UUID,
    payload: ApplyCompRevisionRequest,
    ctx: TenantContext = Depends(
        require_permission("performance.approve", sensitive_flag="emp.compensation.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> AppraisalReviewResponse:
    return await service.apply_merit_compensation_handoff(session, ctx, review_id, payload)


@router.post(
    "/reviews/{review_id}/acknowledge",
    response_model=AppraisalReviewResponse,
)
async def acknowledge_review(
    review_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("performance.self")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> AppraisalReviewResponse:
    return await service.acknowledge_released_review(session, ctx, review_id)


@router.get("/reviews/{review_id}/letter.pdf")
async def download_appraisal_letter_pdf(
    review_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("performance.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    pdf_bytes = await service.generate_appraisal_letter_pdf(session, ctx, review_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="appraisal_{review_id}.pdf"'
        },
    )
