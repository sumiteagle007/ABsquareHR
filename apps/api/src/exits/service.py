"""Exit Management Service: Notice LWD math, F&F Settlement computation & <1s LWD revocation."""

from __future__ import annotations

import calendar
import logging
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from src.core.redis import AuthVersionStore
from src.employees.models import Employee, EmployeeCompHistory, EmployeeSensitiveData
from src.exits.models import ExitRequest
from src.exits.schemas import EssResignationCreateRequest, ExitCreateRequest, ExitResponse
from src.identity.dependencies import (
    actor_can_access_employee,
    build_employee_target_context,
    load_actor_grants,
    load_actor_reporting_sets,
)
from src.identity.models import TenantMembership
from src.identity.rbac import evaluate_tuple_permission
from src.identity.service import write_audit_log
from src.leave.ledger import compute_available_balance
from src.leave.models import LeaveBalance, LeaveType
from src.notifications.service import dispatch_notification
from src.onboarding.models import LetterTemplate
from src.onboarding.service import create_default_exit_clearances, render_safe_letter
from src.org.models import Branch, Designation, LegalEntity
from src.payroll.engine import (
    FnfSettlementInput,
    SegmentPayrollInput,
    compute_denominator_days,
    compute_payable_and_lop_days,
    compute_segmented_employee_payroll,
)
from src.payroll.exports import build_payslip_pdf_bytes
from src.payroll.formula import DEFAULT_INDIA_SALARY_COMPONENTS, parse_component_specs
from src.payroll.models import EmployeeLoan, SalaryStructure
from src.payroll.service import _load_published_rule_records

ZERO = Decimal("0.00")
logger = logging.getLogger(__name__)


def calculate_notice_lwd(resignation_date: date, notice_period_days: int) -> date:
    """Compute Last Working Day from resignation date and notice period days."""
    return resignation_date + timedelta(days=max(0, notice_period_days))


def calculate_service_tenure(doj: date, lwd: date) -> tuple[int, int]:
    """Compute (completed_years, extra_months) between DOJ and LWD for Gratuity."""
    if lwd < doj:
        return 0, 0
    total_months = (lwd.year - doj.year) * 12 + (lwd.month - doj.month)
    if lwd.day < doj.day:
        total_months -= 1
    total_months = max(0, total_months)
    return total_months // 12, total_months % 12


def _to_exit_response(
    ex: ExitRequest,
    emp: Employee,
    *,
    include_fnf_financials: bool = True,
) -> ExitResponse:
    return ExitResponse(
        id=ex.id,
        employee_id=ex.employee_id,
        emp_code=emp.emp_code,
        emp_name=f"{emp.first_name} {emp.last_name}".strip(),
        separation_type=ex.separation_type,
        initiated_by_role=ex.initiated_by_role,
        resignation_date=ex.resignation_date,
        notice_period_days=ex.notice_period_days,
        calculated_lwd=ex.calculated_lwd,
        approved_lwd=ex.approved_lwd,
        notice_buyout_days=ex.notice_buyout_days,
        notice_shortfall_days=ex.notice_shortfall_days,
        encashable_leave_days=ex.encashable_leave_days,
        reason=ex.reason,
        status=ex.status,
        fnf_summary=dict(ex.fnf_summary_jsonb or {}) if include_fnf_financials else {},
        access_revoked_at=ex.access_revoked_at,
        created_at=ex.created_at,
    )


async def list_exit_requests(session: AsyncSession, ctx: TenantContext) -> list[ExitResponse]:
    grants = await load_actor_grants(session, ctx)
    _actor_emp_id, direct_ids, subtree_ids = await load_actor_reporting_sets(session, ctx)
    has_payroll_flag = any("payroll.run.view" in g.sensitive_flags for g in grants)

    rows = (
        await session.execute(
            select(ExitRequest, Employee)
            .join(
                Employee,
                (Employee.id == ExitRequest.employee_id)
                & (Employee.tenant_id == ExitRequest.tenant_id),
            )
            .where(ExitRequest.tenant_id == ctx.tenant_id, ExitRequest.deleted_at.is_(None))
            .order_by(ExitRequest.created_at.desc())
        )
    ).all()

    visible: list[ExitResponse] = []
    for ex, emp in rows:
        is_self = emp.membership_id is not None and emp.membership_id == ctx.membership_id
        target = build_employee_target_context(
            target_membership_id=emp.membership_id,
            target_entity_id=emp.legal_entity_id,
            target_branch_id=emp.branch_id,
            target_dept_id=emp.dept_id,
            target_emp_id=emp.id,
            direct_report_ids=direct_ids,
            subtree_ids=subtree_ids,
        )
        can_view = is_self or evaluate_tuple_permission(
            grants,
            actor_membership_id=ctx.membership_id,
            required_permission="exit.view",
            target=target,
        )
        if can_view:
            show_fnf = has_payroll_flag or (is_self and ex.status in {"fnf_computed", "completed"})
            visible.append(_to_exit_response(ex, emp, include_fnf_financials=show_fnf))
    return visible


async def create_exit_request(
    session: AsyncSession, ctx: TenantContext, payload: ExitCreateRequest
) -> ExitResponse:
    emp = (
        await session.execute(
            select(Employee).where(
                Employee.tenant_id == ctx.tenant_id,
                Employee.id == payload.employee_id,
                Employee.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if emp is None:
        raise NotFoundError("Employee not found.")

    # BUG-102: Enforce target employee RBAC scope on HR-initiated separation
    grants = await load_actor_grants(session, ctx)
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
        grants,
        actor_membership_id=ctx.membership_id,
        required_permission="exit.create",
        target=target,
    ):
        raise ForbiddenError(
            "You do not have HR separation permission for this employee.",
            code="EXIT_CREATE_FORBIDDEN",
        )
    if emp.status == "exited":
        raise ConflictError("Employee is already exited.", code="EMPLOYEE_ALREADY_EXITED")

    active_exit = (
        await session.execute(
            select(ExitRequest).where(
                ExitRequest.tenant_id == ctx.tenant_id,
                ExitRequest.employee_id == emp.id,
                ExitRequest.status.in_(["initiated", "approved", "fnf_computed"]),
                ExitRequest.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if active_exit is not None:
        raise ConflictError("An active separation record already exists for this employee.", code="EXIT_EXISTS")

    calc_lwd = calculate_notice_lwd(payload.resignation_date, payload.notice_period_days)
    final_lwd = payload.approved_lwd or calc_lwd

    # Auto-detect encashable leave balance if not explicitly overridden
    encash_days = payload.encashable_leave_days
    if encash_days is None:
        bal_rows = (
            await session.execute(
                select(LeaveBalance, LeaveType)
                .join(
                    LeaveType,
                    (LeaveType.id == LeaveBalance.leave_type_id)
                    & (LeaveType.tenant_id == LeaveBalance.tenant_id),
                )
                .where(
                    LeaveBalance.tenant_id == ctx.tenant_id,
                    LeaveBalance.employee_id == emp.id,
                    LeaveBalance.leave_year == final_lwd.year,
                    LeaveType.encashable.is_(True),
                )
            )
        ).all()
        encash_days = sum((max(ZERO, compute_available_balance(b)) for b, _lt in bal_rows), ZERO)

    ex = ExitRequest(
        tenant_id=ctx.tenant_id,
        employee_id=emp.id,
        separation_type=payload.separation_type,
        initiated_by_role="hr",
        resignation_date=payload.resignation_date,
        notice_period_days=payload.notice_period_days,
        calculated_lwd=calc_lwd,
        approved_lwd=final_lwd,
        notice_buyout_days=payload.notice_buyout_days,
        notice_shortfall_days=payload.notice_shortfall_days,
        encashable_leave_days=encash_days,
        reason=payload.reason,
        status="approved",
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(ex)
    emp.status = "notice"
    emp.updated_by = ctx.identity_id
    await session.flush()
    await create_default_exit_clearances(
        session,
        tenant_id=ctx.tenant_id,
        exit_request_id=ex.id,
        actor_identity_id=ctx.identity_id,
    )

    if emp.membership_id is not None:
        await dispatch_notification(
            session=session,
            tenant_id=ctx.tenant_id,
            recipient_membership_id=emp.membership_id,
            event_type="exit.initiated",
            title="Separation record created",
            body=(
                f"Your separation ({payload.separation_type}) has been recorded "
                f"with LWD {final_lwd.isoformat()}."
            ),
            payload={"exit_id": str(ex.id)},
            send_email=True,
        )

    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="exit.initiated",
        entity_type="exit_request",
        entity_id=ex.id,
        after_jsonb={"separation_type": ex.separation_type, "approved_lwd": final_lwd.isoformat()},
    )
    await session.flush()
    return _to_exit_response(ex, emp)


async def load_exit_for_actor(
    session: AsyncSession,
    ctx: TenantContext,
    exit_id: uuid.UUID,
    *,
    permission: str,
    for_update: bool = False,
) -> tuple[ExitRequest, Employee]:
    """Load an exit and require the actor's permission on that employee."""
    stmt = (
        select(ExitRequest, Employee)
        .join(
            Employee,
            (Employee.id == ExitRequest.employee_id)
            & (Employee.tenant_id == ExitRequest.tenant_id),
        )
        .where(
            ExitRequest.tenant_id == ctx.tenant_id,
            ExitRequest.id == exit_id,
            ExitRequest.deleted_at.is_(None),
        )
    )
    if for_update:
        stmt = stmt.with_for_update()
    row = (await session.execute(stmt)).one_or_none()
    if row is None:
        raise NotFoundError("Exit request not found.")
    ex, emp = row
    if not await actor_can_access_employee(session, ctx, emp, permission):
        raise ForbiddenError(
            "You do not have permission to act on this employee's exit.",
            code="EXIT_SCOPE_FORBIDDEN",
        )
    return ex, emp


async def compute_exit_fnf(
    session: AsyncSession, ctx: TenantContext, exit_id: uuid.UUID
) -> ExitResponse:
    ex, emp = await load_exit_for_actor(
        session, ctx, exit_id, permission="payroll.run.edit", for_update=True
    )
    if ex.status == "completed":
        raise ConflictError("Exit F&F is already completed.", code="EXIT_COMPLETED")
    if ex.status == "withdrawn":
        raise ConflictError("Withdrawn exits cannot be settled.", code="EXIT_WITHDRAWN")
    if ex.status not in {"initiated", "approved", "fnf_computed"}:
        raise ConflictError("Exit is not ready for F&F computation.", code="EXIT_INVALID_STATE")

    lwd = ex.approved_lwd or ex.calculated_lwd
    cal_days = calendar.monthrange(lwd.year, lwd.month)[1]
    p_start = date(lwd.year, lwd.month, 1)
    p_end = date(lwd.year, lwd.month, cal_days)

    comp = (
        await session.execute(
            select(EmployeeCompHistory)
            .where(
                EmployeeCompHistory.tenant_id == ctx.tenant_id,
                EmployeeCompHistory.employee_id == emp.id,
                EmployeeCompHistory.deleted_at.is_(None),
            )
            .order_by(EmployeeCompHistory.effective_from.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if comp is None:
        raise ConflictError("Employee has no compensation record for F&F computation.", code="NO_COMPENSATION")

    branch = (
        await session.execute(
            select(Branch).where(Branch.tenant_id == ctx.tenant_id, Branch.id == emp.branch_id)
        )
    ).scalar_one_or_none()
    state_code = branch.state_code if branch else "MH"

    specs = parse_component_specs(list(DEFAULT_INDIA_SALARY_COMPONENTS))
    if comp.salary_structure_id:
        st = (
            await session.execute(
                select(SalaryStructure).where(
                    SalaryStructure.tenant_id == ctx.tenant_id,
                    SalaryStructure.id == comp.salary_structure_id,
                )
            )
        ).scalar_one_or_none()
        if st:
            specs = parse_component_specs(list(st.components_formula_jsonb or []))

    denom = compute_denominator_days(
        pay_year=lwd.year,
        pay_month=lwd.month,
        day_calc_basis="calendar_days",
    )
    paid_d, lop_d = compute_payable_and_lop_days(
        period_start=p_start,
        period_end=p_end,
        segment_start=p_start,
        segment_end=p_end,
        doj=emp.doj,
        lwd=lwd,
        day_calc_basis="calendar_days",
        denominator_days=denom,
        attendance_lop_days=ZERO,
    )

    # Full outstanding loan balance recovery on F&F
    loans = (
        await session.execute(
            select(EmployeeLoan).where(
                EmployeeLoan.tenant_id == ctx.tenant_id,
                EmployeeLoan.employee_id == emp.id,
                EmployeeLoan.status == "active",
                EmployeeLoan.balance_amt > ZERO,
                EmployeeLoan.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    total_loan_recovery = sum((ln.balance_amt for ln in loans), ZERO)

    sens = (
        await session.execute(
            select(EmployeeSensitiveData).where(
                EmployeeSensitiveData.tenant_id == ctx.tenant_id,
                EmployeeSensitiveData.employee_id == emp.id,
            )
        )
    ).scalar_one_or_none()

    svc_years, svc_months = calculate_service_tenure(emp.doj, lwd)
    rules = await _load_published_rule_records(session, "IN")
    fnf_outputs = compute_segmented_employee_payroll(
        emp_code=emp.emp_code,
        emp_name=f"{emp.first_name} {emp.last_name}".strip(),
        gender=emp.gender,
        has_valid_pan=bool(sens and sens.pan_enc),
        has_uan=bool(sens and sens.uan),
        has_esic=bool(sens and sens.esic_no),
        has_bank_account=bool(sens and sens.bank_account_enc and sens.bank_ifsc),
        payout_status="ready",
        is_dry_run=False,
        country_code="IN",
        pay_year=lwd.year,
        pay_month=lwd.month,
        period_start=p_start,
        period_end=p_end,
        segments=[
            SegmentPayrollInput(
                segment_start=p_start,
                segment_end=lwd,
                state_code=state_code,
                specs=specs,
                annual_ctc=comp.annual_ctc,
                monthly_gross=comp.monthly_gross,
                paid_days=paid_d,
                lop_days=lop_d,
                denominator_days=denom,
                day_calc_basis="calendar_days",
            )
        ],
        rules=rules,
        loan_emi_amount=total_loan_recovery,
        fnf_input=FnfSettlementInput(
            encashable_leave_days=ex.encashable_leave_days,
            notice_buyout_days=ex.notice_buyout_days,
            notice_shortfall_days=ex.notice_shortfall_days,
            completed_service_years=svc_years,
            extra_service_months=svc_months,
        ),
    )

    out = fnf_outputs[0]
    ex.fnf_summary_jsonb = {
        "service_years": svc_years,
        "service_months": svc_months,
        "lwd": lwd.isoformat(),
        "paid_days": str(out.paid_days),
        "gross_pay": str(out.gross_pay),
        "total_deductions": str(out.total_deductions),
        "net_settlement": str(out.net_pay),
        "loan_recovery": str(total_loan_recovery),
        "blockers": out.blockers,
        "lines": out.snapshot.get("lines", []),
    }
    ex.status = "fnf_computed"
    ex.updated_by = ctx.identity_id

    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="exit.fnf_computed",
        entity_type="exit_request",
        entity_id=ex.id,
        after_jsonb={"net_settlement": str(out.net_pay)},
    )
    await session.flush()
    return _to_exit_response(ex, emp)


async def complete_exit_and_revoke_access(
    session: AsyncSession,
    ctx: TenantContext,
    exit_id: uuid.UUID,
    auth_store: AuthVersionStore,
) -> ExitResponse:
    """Finalize separation, mark employee exited, and bump auth_version for <1s JWT revocation."""
    ex, emp = await load_exit_for_actor(
        session, ctx, exit_id, permission="exit.approve", for_update=True
    )
    if ex.status == "completed":
        raise ConflictError("Exit is already completed.", code="EXIT_ALREADY_COMPLETED")
    if ex.status != "fnf_computed":
        raise ConflictError(
            "Complete the exit only after full-and-final settlement is computed.",
            code="EXIT_FNF_REQUIRED",
        )

    now = datetime.now(UTC)
    emp.status = "exited"
    emp.updated_by = ctx.identity_id
    ex.status = "completed"
    ex.access_revoked_at = now
    ex.updated_by = ctx.identity_id

    if emp.membership_id is not None:
        mem = (
            await session.execute(
                select(TenantMembership).where(
                    TenantMembership.tenant_id == ctx.tenant_id,
                    TenantMembership.id == emp.membership_id,
                )
            )
        ).scalar_one_or_none()
        if mem is not None:
            mem.status = "inactive"
            mem.auth_version += 1
            mem.updated_by = ctx.identity_id
            try:
                await auth_store.set_auth_version(ctx.tenant_id, mem.identity_id, mem.auth_version)
            except Exception:
                logger.warning("Redis auth_version sync failed during exit; DB fallback remains active.")

    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="exit.completed_access_revoked",
        entity_type="exit_request",
        entity_id=ex.id,
        after_jsonb={"employee_id": str(emp.id), "revoked_at": now.isoformat()},
    )
    await session.flush()
    return _to_exit_response(ex, emp)


async def submit_my_resignation(
    session: AsyncSession, ctx: TenantContext, payload: EssResignationCreateRequest
) -> ExitResponse:
    emp = (
        await session.execute(
            select(Employee).where(
                Employee.tenant_id == ctx.tenant_id,
                Employee.membership_id == ctx.membership_id,
                Employee.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if emp is None:
        raise NotFoundError("No employee profile linked to your membership.")

    calc_lwd = calculate_notice_lwd(payload.resignation_date, payload.notice_period_days)
    req_lwd = payload.requested_lwd or calc_lwd
    shortfall = Decimal(str(max(0, (calc_lwd - req_lwd).days)))

    ex = ExitRequest(
        tenant_id=ctx.tenant_id,
        employee_id=emp.id,
        separation_type="resignation",
        initiated_by_role="employee",
        resignation_date=payload.resignation_date,
        notice_period_days=payload.notice_period_days,
        calculated_lwd=calc_lwd,
        approved_lwd=req_lwd,
        notice_buyout_days=payload.notice_buyout_days,
        notice_shortfall_days=shortfall,
        encashable_leave_days=ZERO,
        reason=payload.reason.strip(),
        status="initiated",
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(ex)
    emp.status = "notice"
    emp.updated_by = ctx.identity_id
    await session.flush()
    await create_default_exit_clearances(
        session,
        tenant_id=ctx.tenant_id,
        exit_request_id=ex.id,
        actor_identity_id=ctx.identity_id,
    )
    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="exit.ess_resignation.submitted",
        entity_type="exit_request",
        entity_id=ex.id,
    )
    await session.flush()
    return _to_exit_response(ex, emp)


async def withdraw_exit_request(
    session: AsyncSession, ctx: TenantContext, exit_id: uuid.UUID
) -> ExitResponse:
    row = (
        await session.execute(
            select(ExitRequest, Employee)
            .join(
                Employee,
                (Employee.id == ExitRequest.employee_id)
                & (Employee.tenant_id == ExitRequest.tenant_id),
            )
            .where(
                ExitRequest.tenant_id == ctx.tenant_id,
                ExitRequest.id == exit_id,
                ExitRequest.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError("Exit request not found.")
    ex, emp = row
    if ex.status == "completed":
        raise ConflictError("Completed exits cannot be withdrawn.", code="EXIT_ALREADY_COMPLETED")

    # BUG-102: Only the resigning employee (for ESS-initiated resignations) or scoped HR approver may withdraw
    grants = await load_actor_grants(session, ctx)
    _actor_emp_id, direct_ids, subtree_ids = await load_actor_reporting_sets(session, ctx)
    is_self = emp.membership_id is not None and emp.membership_id == ctx.membership_id
    target = build_employee_target_context(
        target_membership_id=emp.membership_id,
        target_entity_id=emp.legal_entity_id,
        target_branch_id=emp.branch_id,
        target_dept_id=emp.dept_id,
        target_emp_id=emp.id,
        direct_report_ids=direct_ids,
        subtree_ids=subtree_ids,
    )
    can_hr_withdraw = evaluate_tuple_permission(
        grants,
        actor_membership_id=ctx.membership_id,
        required_permission="exit.approve",
        target=target,
    )
    if not can_hr_withdraw and not (is_self and ex.initiated_by_role == "employee"):
        raise ForbiddenError(
            "Only the resigning employee (for self-resignations) or HR approver may withdraw this exit.",
            code="EXIT_WITHDRAW_FORBIDDEN",
        )
    has_payroll_flag = any("payroll.run.view" in g.sensitive_flags for g in grants)

    ex.status = "withdrawn"
    ex.updated_by = ctx.identity_id
    emp.status = "active"
    emp.updated_by = ctx.identity_id
    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="exit.withdrawn",
        entity_type="exit_request",
        entity_id=ex.id,
    )
    await session.flush()
    return _to_exit_response(ex, emp, include_fnf_financials=has_payroll_flag)


async def generate_exit_letter_pdf(
    session: AsyncSession,
    ctx: TenantContext,
    *,
    exit_id: uuid.UUID,
    letter_type: str,
) -> bytes:
    kind = letter_type.strip().lower()
    if kind not in {"relieving", "experience"}:
        raise ConflictError("Supported exit letters are 'relieving' and 'experience'.")

    row = (
        await session.execute(
            select(ExitRequest, Employee)
            .join(
                Employee,
                (Employee.id == ExitRequest.employee_id)
                & (Employee.tenant_id == ExitRequest.tenant_id),
            )
            .where(
                ExitRequest.tenant_id == ctx.tenant_id,
                ExitRequest.id == exit_id,
                ExitRequest.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError("Exit request not found.")
    ex, emp = row
    if ex.status != "completed":
        raise ConflictError(
            "Relieving and experience letters can only be issued after separation is completed.",
            code="EXIT_NOT_COMPLETED",
        )

    grants = await load_actor_grants(session, ctx)
    _actor_emp_id, direct_ids, subtree_ids = await load_actor_reporting_sets(session, ctx)
    is_self = emp.membership_id is not None and emp.membership_id == ctx.membership_id
    target = build_employee_target_context(
        target_membership_id=emp.membership_id,
        target_entity_id=emp.legal_entity_id,
        target_branch_id=emp.branch_id,
        target_dept_id=emp.dept_id,
        target_emp_id=emp.id,
        direct_report_ids=direct_ids,
        subtree_ids=subtree_ids,
    )
    if not is_self and not evaluate_tuple_permission(
        grants,
        actor_membership_id=ctx.membership_id,
        required_permission="exit.view",
        target=target,
    ):
        raise ForbiddenError("You do not have permission to download letters for this employee.")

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
                Designation.id == emp.designation_id,
            )
        )
    ).scalar_one_or_none()
    tpl = (
        await session.execute(
            select(LetterTemplate).where(
                LetterTemplate.tenant_id == ctx.tenant_id,
                LetterTemplate.legal_entity_id == entity.id,
                LetterTemplate.template_code == kind,
                LetterTemplate.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()

    lwd_iso = (ex.approved_lwd or ex.calculated_lwd).isoformat()
    emp_name = f"{emp.first_name} {emp.last_name}".strip()
    desig_name = desig.name if desig else "Team Member"
    default_body = (
        "This is to certify that {{emp_name}} ({{emp_code}}) served as {{designation}} "
        "at {{company_name}} from {{doj}} to {{lwd}} and stands relieved of all duties."
    )
    rendered = render_safe_letter(
        tpl.body_template if tpl else default_body,
        {
            "emp_name": emp_name,
            "emp_code": emp.emp_code,
            "designation": desig_name,
            "company_name": entity.name,
            "doj": emp.doj.isoformat(),
            "lwd": lwd_iso,
        },
    )

    pseudo_snapshot = {
        "watermark": f"{kind.upper()} LETTER",
        "pay_year": (ex.approved_lwd or ex.calculated_lwd).year,
        "pay_month": (ex.approved_lwd or ex.calculated_lwd).month,
        "emp_name": emp_name,
        "emp_code": emp.emp_code,
        "state_code": desig_name,
        "segment_start": emp.doj.isoformat(),
        "segment_end": lwd_iso,
        "paid_days": "0",
        "lop_days": "0",
        "denominator_days": "0",
        "gross_pay": "0.00",
        "total_deductions": "0.00",
        "net_pay": "0.00",
        "tax_regime": kind,
        "lines": [
            {"name": rendered[i : i + 38], "category": kind.upper(), "amount": "-"}
            for i in range(0, len(rendered), 38)
        ],
    }
    return build_payslip_pdf_bytes(pseudo_snapshot, company_name=entity.name)
