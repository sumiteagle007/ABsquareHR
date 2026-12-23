"""Runtime approval orchestration & Unified Task Inbox service."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.builders.engine import simulate_conditional_workflow
from src.core.database import TenantContext
from src.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from src.employees.models import Employee, EmployeeDocument
from src.identity.dependencies import load_actor_grants
from src.identity.models import Role, TenantMembership, UserRoleAssignment
from src.identity.service import write_audit_log
from src.notifications.models import Notification
from src.payroll.models import PayrollRun
from src.workflows.engine import (
    compute_sla_aging,
    resolve_next_approver,
    resolve_workflow_step_progression,
)
from src.workflows.models import ApprovalInstance, ApprovalStepAction, ApprovalWorkflow
from src.workflows.schemas import (
    ApprovalDecisionRequest,
    ApprovalDecisionResponse,
    BulkApproveRequest,
    BulkApproveResponse,
    TaskInboxItem,
    TaskInboxResponse,
)


async def _find_role_approver(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    role_code: str,
    *,
    exclude_membership_id: uuid.UUID | None = None,
) -> uuid.UUID | None:
    """BUG-106: Deterministically select earliest active member holding role_code (never 500s on >=2)."""
    stmt = (
        select(TenantMembership.id)
        .join(
            UserRoleAssignment,
            (UserRoleAssignment.membership_id == TenantMembership.id)
            & (UserRoleAssignment.tenant_id == TenantMembership.tenant_id),
        )
        .join(
            Role,
            (Role.id == UserRoleAssignment.role_id)
            & (Role.tenant_id == UserRoleAssignment.tenant_id),
        )
        .where(
            TenantMembership.tenant_id == tenant_id,
            TenantMembership.status == "active",
            TenantMembership.deleted_at.is_(None),
            Role.code == role_code,
            UserRoleAssignment.deleted_at.is_(None),
        )
        .order_by(TenantMembership.created_at.asc())
    )
    if exclude_membership_id is not None:
        stmt = stmt.where(TenantMembership.id != exclude_membership_id)
    return (await session.execute(stmt.limit(1))).scalar_one_or_none()


async def _find_hr_fallback(session: AsyncSession, tenant_id: uuid.UUID) -> uuid.UUID | None:
    for role_code in ("hr_head", "company_owner"):
        mid = await _find_role_approver(session, tenant_id, role_code)
        if mid is not None:
            return mid
    return None


_ENTITY_TO_WORKFLOW_MODULE: dict[str, str] = {
    "leave_request": "leave",
    "attendance_regularization": "attendance",
    "od_request": "attendance",
    "expense_claim": "expense",
    "exit_request": "exit",
    "job_requisition": "recruitment",
}


async def start_approval_instance(
    *,
    session: AsyncSession,
    tenant_id: uuid.UUID,
    entity_type: str,
    entity_id: uuid.UUID,
    requester_membership_id: uuid.UUID,
    candidate_approvers: list[uuid.UUID | None],
    sla_hours: int = 48,
    context_payload: dict[str, Any] | None = None,
) -> ApprovalInstance:
    """Create a pending approval_instance wired to configured multi-step ApprovalWorkflow (BUG-108)."""
    active_ids = set(
        (
            await session.execute(
                select(TenantMembership.id).where(
                    TenantMembership.tenant_id == tenant_id,
                    TenantMembership.status == "active",
                    TenantMembership.deleted_at.is_(None),
                )
            )
        ).scalars().all()
    )
    hr_fallback = await _find_hr_fallback(session, tenant_id)

    wf_module = _ENTITY_TO_WORKFLOW_MODULE.get(entity_type, entity_type)
    wf = (
        await session.execute(
            select(ApprovalWorkflow)
            .where(
                ApprovalWorkflow.tenant_id == tenant_id,
                ApprovalWorkflow.module == wf_module,
                ApprovalWorkflow.is_active.is_(True),
                ApprovalWorkflow.deleted_at.is_(None),
            )
            .order_by(ApprovalWorkflow.workflow_version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    chosen_wf_id: uuid.UUID | None = None
    chosen_wf_version = 1
    chosen_sla = sla_hours
    effective_candidates = list(candidate_approvers)

    if wf is not None and wf.steps_jsonb:
        sim = simulate_conditional_workflow(
            conditions_jsonb=dict(wf.conditions_jsonb or {}),
            steps_jsonb=list(wf.steps_jsonb or []),
            sample_context=context_payload or {},
            delegation_rules_jsonb=dict(wf.delegation_rules_jsonb or {}),
            default_sla_hours=wf.sla_escalation_hours,
        )
        if sim.workflow_matched and sim.active_steps:
            chosen_wf_id = wf.id
            chosen_wf_version = wf.workflow_version
            first_step = sim.active_steps[0]
            chosen_sla = first_step.sla_hours
            if first_step.resolved_role_after_ooo != "reporting_manager":
                role_cand = await _find_role_approver(
                    session,
                    tenant_id,
                    first_step.resolved_role_after_ooo,
                    exclude_membership_id=requester_membership_id,
                )
                effective_candidates = [role_cand, *effective_candidates]

    approver_id = resolve_next_approver(
        requester_membership_id=requester_membership_id,
        candidate_approvers=effective_candidates,
        active_membership_ids=active_ids,
        hr_fallback_membership_id=hr_fallback,
    )

    instance = ApprovalInstance(
        tenant_id=tenant_id,
        workflow_id=chosen_wf_id,
        workflow_version=chosen_wf_version,
        entity_type=entity_type,
        entity_id=entity_id,
        requester_membership_id=requester_membership_id,
        current_step=1,
        assigned_approver_membership_id=approver_id,
        sla_due_at=datetime.now(UTC) + timedelta(hours=chosen_sla),
        status="pending",
        created_by=requester_membership_id,
        updated_by=requester_membership_id,
    )
    session.add(instance)
    await session.flush()

    if approver_id is not None and approver_id in active_ids:
        label = entity_type.replace("_", " ").title()
        session.add(
            Notification(
                tenant_id=tenant_id,
                recipient_membership_id=approver_id,
                channel="in_app",
                event_type="approval.requested",
                title=f"Approval Requested: {label}",
                body=f"A {entity_type.replace('_', ' ')} is awaiting your review in Task Inbox.",
                payload_jsonb={
                    "instance_id": str(instance.id),
                    "entity_type": entity_type,
                    "entity_id": str(entity_id),
                    "step": 1,
                },
            )
        )

    return instance


async def cancel_approval_instance(
    *,
    session: AsyncSession,
    tenant_id: uuid.UUID,
    entity_type: str,
    entity_id: uuid.UUID,
) -> None:
    """Atomically cancel open approval_instance when parent request is withdrawn."""
    inst = (
        await session.execute(
            select(ApprovalInstance).where(
                ApprovalInstance.tenant_id == tenant_id,
                ApprovalInstance.entity_type == entity_type,
                ApprovalInstance.entity_id == entity_id,
                ApprovalInstance.status == "pending",
            )
        )
    ).scalar_one_or_none()
    if inst is not None:
        inst.status = "cancelled"


async def act_on_approval_instance(
    *,
    session: AsyncSession,
    ctx: TenantContext,
    instance_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
) -> ApprovalDecisionResponse:
    inst = (
        await session.execute(
            select(ApprovalInstance).where(
                ApprovalInstance.id == instance_id,
                ApprovalInstance.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if inst is None:
        raise NotFoundError("Approval request not found.")
    if inst.status != "pending":
        raise ConflictError(f"Approval request is already {inst.status}.", code="APPROVAL_CLOSED")
    if inst.requester_membership_id == ctx.membership_id:
        raise ForbiddenError("Self-approval is strictly prohibited.", code="SELF_APPROVAL_BLOCKED")
    if inst.assigned_approver_membership_id != ctx.membership_id:
        raise ForbiddenError("You are not the assigned approver for this step.")
    if payload.decision == "reject" and (not payload.remarks or not payload.remarks.strip()):
        raise ConflictError("Remarks are required when rejecting a request.", code="REMARKS_REQUIRED")

    acted_step = inst.current_step
    next_status = "approved" if payload.decision == "approve" else "rejected"
    next_step = acted_step

    if payload.decision == "approve" and inst.workflow_id is not None:
        wf = (
            await session.execute(
                select(ApprovalWorkflow).where(
                    ApprovalWorkflow.tenant_id == ctx.tenant_id,
                    ApprovalWorkflow.id == inst.workflow_id,
                )
            )
        ).scalar_one_or_none()
        if wf is not None and wf.steps_jsonb:
            next_status, next_step, next_role, next_sla = resolve_workflow_step_progression(
                steps_jsonb=list(wf.steps_jsonb),
                delegation_rules_jsonb=dict(wf.delegation_rules_jsonb or {}),
                current_step=acted_step,
                decision=payload.decision,
                default_sla_hours=wf.sla_escalation_hours,
            )
            if next_status == "pending" and next_role is not None:
                active_ids = set(
                    (
                        await session.execute(
                            select(TenantMembership.id).where(
                                TenantMembership.tenant_id == ctx.tenant_id,
                                TenantMembership.status == "active",
                                TenantMembership.deleted_at.is_(None),
                            )
                        )
                    ).scalars().all()
                )
                hr_fallback = await _find_hr_fallback(session, ctx.tenant_id)
                next_cand = await _find_role_approver(
                    session,
                    ctx.tenant_id,
                    next_role,
                    exclude_membership_id=inst.requester_membership_id,
                )
                inst.assigned_approver_membership_id = resolve_next_approver(
                    requester_membership_id=inst.requester_membership_id,
                    candidate_approvers=[next_cand],
                    active_membership_ids=active_ids,
                    hr_fallback_membership_id=hr_fallback,
                )
                inst.current_step = next_step
                inst.sla_due_at = datetime.now(UTC) + timedelta(hours=next_sla)

    inst.status = next_status
    inst.updated_by = ctx.identity_id

    session.add(
        ApprovalStepAction(
            tenant_id=ctx.tenant_id,
            instance_id=inst.id,
            step_no=acted_step,
            approver_membership_id=ctx.membership_id,
            decision="approved" if payload.decision == "approve" else "rejected",
            remarks=payload.remarks,
        )
    )

    if inst.status in {"approved", "rejected"}:
        label = inst.entity_type.replace("_", " ").title()
        remarks_suffix = (
            f": {payload.remarks.strip()}"
            if payload.remarks and payload.remarks.strip()
            else "."
        )
        session.add(
            Notification(
                tenant_id=ctx.tenant_id,
                recipient_membership_id=inst.requester_membership_id,
                channel="in_app",
                event_type=f"approval.{inst.status}",
                title=f"{label} {inst.status.title()}",
                body=f"Your {inst.entity_type.replace('_', ' ')} has been {inst.status}{remarks_suffix}",
                payload_jsonb={
                    "instance_id": str(inst.id),
                    "entity_type": inst.entity_type,
                    "entity_id": str(inst.entity_id),
                    "status": inst.status,
                },
            )
        )
        if inst.entity_type == "leave_request":
            from src.leave.service import finalize_leave_decision

            await finalize_leave_decision(
                session=session,
                ctx=ctx,
                request_id=inst.entity_id,
                approved=(inst.status == "approved"),
            )
        elif inst.entity_type == "attendance_regularization":
            from src.attendance.service import finalize_regularization_decision

            await finalize_regularization_decision(
                session=session,
                ctx=ctx,
                reg_id=inst.entity_id,
                approved=(inst.status == "approved"),
            )
        elif inst.entity_type == "od_request":
            from src.attendance.service import finalize_od_decision

            await finalize_od_decision(
                session=session,
                ctx=ctx,
                od_id=inst.entity_id,
                approved=(inst.status == "approved"),
            )
        elif inst.entity_type == "job_requisition":
            from src.recruitment.service import finalize_requisition_decision

            await finalize_requisition_decision(
                session=session,
                ctx=ctx,
                req_id=inst.entity_id,
                approved=(inst.status == "approved"),
            )
        elif inst.entity_type == "appraisal_review":
            from src.performance.service import finalize_appraisal_inbox_decision

            await finalize_appraisal_inbox_decision(
                session=session,
                ctx=ctx,
                review_id=inst.entity_id,
                approved=(inst.status == "approved"),
            )
    elif inst.status == "pending" and inst.assigned_approver_membership_id is not None:
        label = inst.entity_type.replace("_", " ").title()
        session.add(
            Notification(
                tenant_id=ctx.tenant_id,
                recipient_membership_id=inst.assigned_approver_membership_id,
                channel="in_app",
                event_type="approval.requested",
                title=f"Step {inst.current_step} Approval: {label}",
                body=(
                    f"A {inst.entity_type.replace('_', ' ')} progressed to Step {inst.current_step} "
                    "and awaits your review."
                ),
                payload_jsonb={
                    "instance_id": str(inst.id),
                    "entity_type": inst.entity_type,
                    "entity_id": str(inst.entity_id),
                    "step": inst.current_step,
                },
            )
        )

    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action=f"approval.{inst.status}_step_{acted_step}",
        entity_type=inst.entity_type,
        entity_id=inst.entity_id,
        after_jsonb={"instance_id": str(inst.id), "step": acted_step, "remarks": payload.remarks},
        support_grant_id=ctx.support_grant_id,
    )

    return ApprovalDecisionResponse(
        instance_id=inst.id,
        entity_type=inst.entity_type,
        entity_id=inst.entity_id,
        status=inst.status,
    )


async def bulk_approve_instances(
    *,
    session: AsyncSession,
    ctx: TenantContext,
    payload: BulkApproveRequest,
) -> BulkApproveResponse:
    approved_ids: list[uuid.UUID] = []
    for inst_id in payload.instance_ids:
        res = await act_on_approval_instance(
            session=session,
            ctx=ctx,
            instance_id=inst_id,
            payload=ApprovalDecisionRequest(decision="approve", remarks=payload.remarks),
        )
        approved_ids.append(res.instance_id)
    return BulkApproveResponse(approved_count=len(approved_ids), approved_ids=approved_ids)


async def list_unified_inbox(session: AsyncSession, ctx: TenantContext) -> TaskInboxResponse:
    """Return Unified Task & Action Inbox (Approvals + Probation + Pending Doc Verifications)."""
    now = datetime.now(UTC)
    items: list[TaskInboxItem] = []

    pending_approvals = (
        await session.execute(
            select(ApprovalInstance)
            .where(
                ApprovalInstance.tenant_id == ctx.tenant_id,
                ApprovalInstance.assigned_approver_membership_id == ctx.membership_id,
                ApprovalInstance.status == "pending",
            )
            .order_by(ApprovalInstance.sla_due_at.asc())
        )
    ).scalars().all()

    for inst in pending_approvals:
        priority, is_overdue, aging_label = compute_sla_aging(inst.sla_due_at, now)
        items.append(
            TaskInboxItem(
                task_id=f"approval:{inst.id}",
                instance_id=inst.id,
                category="approval",
                entity_type=inst.entity_type,
                entity_id=inst.entity_id,
                title=(
                    "OD Request"
                    if inst.entity_type == "od_request"
                    else inst.entity_type.replace("_", " ").title()
                ),
                subtitle=f"Step {inst.current_step} • Workflow v{inst.workflow_version}",
                priority=priority,
                due_at=inst.sla_due_at,
                is_overdue=is_overdue,
                aging_label=aging_label,
                can_bulk_approve=True,
            )
        )

    grants = await load_actor_grants(session, ctx)
    can_review_hr = any("emp.edit" in g.permissions for g in grants)

    if can_review_hr:
        horizon = now.date() + timedelta(days=30)
        prob_emps = (
            await session.execute(
                select(Employee).where(
                    Employee.tenant_id == ctx.tenant_id,
                    Employee.status == "probation",
                    Employee.probation_end_date.is_not(None),
                    Employee.probation_end_date <= horizon,
                    Employee.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        for emp in prob_emps:
            assert emp.probation_end_date is not None
            due_dt = datetime.combine(emp.probation_end_date, datetime.min.time(), tzinfo=UTC)
            priority, is_overdue, aging_label = compute_sla_aging(due_dt, now)
            items.append(
                TaskInboxItem(
                    task_id=f"probation:{emp.id}",
                    category="probation",
                    entity_type="employee",
                    entity_id=emp.id,
                    title=f"Probation Review: {emp.first_name} {emp.last_name}",
                    subtitle=f"{emp.emp_code} • Ends {emp.probation_end_date.isoformat()}",
                    priority=priority,
                    due_at=due_dt,
                    is_overdue=is_overdue,
                    aging_label=aging_label,
                    can_bulk_approve=False,
                )
            )

        pending_docs = (
            await session.execute(
                select(EmployeeDocument).where(
                    EmployeeDocument.tenant_id == ctx.tenant_id,
                    EmployeeDocument.verification_status == "pending",
                    EmployeeDocument.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        for doc in pending_docs:
            due_dt = doc.created_at + timedelta(hours=72)
            priority, is_overdue, aging_label = compute_sla_aging(due_dt, now)
            items.append(
                TaskInboxItem(
                    task_id=f"doc:{doc.id}",
                    category="document_verification",
                    entity_type="employee_document",
                    entity_id=doc.id,
                    title=f"Verify Document: {doc.file_name}",
                    subtitle=f"Type: {doc.doc_type} • Scan: {doc.scan_status}",
                    priority=priority,
                    due_at=due_dt,
                    is_overdue=is_overdue,
                    aging_label=aging_label,
                    can_bulk_approve=False,
                )
            )

    can_view_payroll = any(
        ("payroll.run.view" in g.permissions and "payroll.run.view" in g.sensitive_flags)
        for g in grants
    )
    if can_view_payroll:
        active_runs = (
            await session.execute(
                select(PayrollRun).where(
                    PayrollRun.tenant_id == ctx.tenant_id,
                    PayrollRun.is_dry_run.is_(False),
                    PayrollRun.status.in_(["draft", "pending_approval"]),
                    PayrollRun.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        for pr in active_runs:
            blockers = list((pr.validation_summary_jsonb or {}).get("blockers", []))
            if blockers:
                items.append(
                    TaskInboxItem(
                        task_id=f"payroll_blocker:{pr.id}",
                        category="payroll_exception",
                        entity_type="payroll_run",
                        entity_id=pr.id,
                        title=f"Payroll Blocker ({pr.pay_year}-{pr.pay_month:02d})",
                        subtitle=f"{len(blockers)} blocker(s): {', '.join(blockers[:2])}",
                        priority="critical",
                        due_at=now,
                        is_overdue=True,
                        aging_label="Resolve now",
                        can_bulk_approve=False,
                    )
                )

    items.sort(key=lambda i: (not i.is_overdue, i.due_at))
    return TaskInboxResponse(
        items=items,
        total=len(items),
        overdue_count=sum(1 for i in items if i.is_overdue),
    )
