"""RCM production catalogs, duty-date sheets, approvals, locks, and dashboards."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.attendance.duty import duty_window, window_contains
from src.attendance.engine import is_weekly_off, resolve_effective_policy
from src.attendance.models import (
    AttendanceDaily,
    AttendancePolicy,
    AttendancePunch,
    EmployeeBreak,
    HolidayCalendar,
    Shift,
)
from src.attendance.service import resolve_active_duty
from src.attendance.shift_resolve import resolve_shift_for_date
from src.core.database import TenantContext
from src.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from src.employees.models import Employee
from src.identity.dependencies import actor_can_access_employee, list_visible_employee_ids, load_actor_grants
from src.identity.rbac import has_capability_grant
from src.identity.service import write_audit_log
from src.leave.engine import leave_fraction_on_date
from src.leave.models import LeaveRequest
from src.org.models import Branch
from src.payroll.models import PayrollRun
from src.production.engine import (
    DEFAULT_STANDARD_BREAK_MINS,
    aux_minutes_from_window,
    break_minutes_from_seconds,
    compute_production_metrics,
    earned_mins,
    expected_net_mins,
    first_last_span_mins,
    intervals_overlap,
    normalize_name,
    provisional_elapsed_mins,
    remarks_required,
    shift_duration_mins,
    validate_remarks,
)
from src.production.models import (
    DailyAuxLog,
    DailyProductionItem,
    DailyProductionSheet,
    EmployeeSowAssignment,
    RcmClient,
    SowAuditLog,
    SowMaster,
    SowTarget,
)
from src.production.schemas import (
    AuxLogResponse,
    ProductionDecisionRequest,
    ProductionItemResponse,
    ProductionSheetResponse,
    ProductionSheetSave,
    RcmClientCreate,
    RcmClientResponse,
    SowAssignmentCreate,
    SowAssignmentResponse,
    SowAuditResponse,
    SowCreate,
    SowResponse,
    SowTargetResponse,
    SowTargetUpsert,
    TeamDashboardResponse,
    TeamDashboardRow,
)

DEFAULT_SOWS: tuple[tuple[str, str, str, Decimal], ...] = (
    ("Patient Demographics / Registration", "FRONT_END", "Accounts", Decimal("20.00")),
    ("Eligibility & Benefits Verification (EV)", "FRONT_END", "Verifications", Decimal("12.00")),
    ("Prior Authorization (PA)", "FRONT_END", "Verifications", Decimal("8.00")),
    ("Medical Coding", "MID_CYCLE", "Charts", Decimal("8.00")),
    ("Charge Entry", "MID_CYCLE", "Claims", Decimal("15.00")),
    ("Claim Scrubbing & Submission", "MID_CYCLE", "Claims", Decimal("20.00")),
    ("Payment Posting (ERA / EOB)", "BACK_END", "Line Items", Decimal("25.00")),
    ("AR Calling / Follow-Up", "BACK_END", "Calls", Decimal("10.00")),
    ("Denial Management & Appeals", "BACK_END", "Claims", Decimal("8.00")),
    ("Credit Balance & Refunds", "BACK_END", "Accounts", Decimal("10.00")),
    ("Patient Billing & Collections", "BACK_END", "Accounts", Decimal("12.00")),
    ("Quality Assurance (QA / Audit)", "QA_SUPPORT", "Charts", Decimal("10.00")),
    ("Credentialing & Enrollment", "QA_SUPPORT", "Accounts", Decimal("6.00")),
)

LOCKED_PAYROLL_STATUSES = frozenset({"approved_pre_disbursement", "disbursed_finalized"})


async def _actor_employee(session: AsyncSession, ctx: TenantContext) -> Employee:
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
        raise NotFoundError("No employee profile linked to your login membership.")
    return emp


async def _employee(session: AsyncSession, tenant_id: uuid.UUID, employee_id: uuid.UUID) -> Employee:
    emp = (
        await session.execute(
            select(Employee).where(
                Employee.id == employee_id,
                Employee.tenant_id == tenant_id,
                Employee.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if emp is None:
        raise NotFoundError("Employee not found.")
    return emp


async def _employee_by_ref(session: AsyncSession, tenant_id: uuid.UUID, employee_ref: str) -> Employee:
    """Accept the employee UUID or the employee ID assigned in the directory, such as AB0021."""
    value = employee_ref.strip()
    try:
        return await _employee(session, tenant_id, uuid.UUID(value))
    except ValueError:
        pass
    emp = (
        await session.execute(
            select(Employee).where(
                Employee.tenant_id == tenant_id,
                Employee.deleted_at.is_(None),
                Employee.emp_code.ilike(value),
            )
        )
    ).scalar_one_or_none()
    if emp is None:
        raise NotFoundError("Employee not found.")
    return emp


async def _require_access(session: AsyncSession, ctx: TenantContext, employee: Employee, permission: str) -> None:
    if not await actor_can_access_employee(session, ctx, employee, permission):
        raise ForbiddenError("You do not have permission to act on this employee.")


async def _audit(
    session: AsyncSession,
    ctx: TenantContext,
    *,
    entity_type: str,
    entity_id: uuid.UUID,
    action: str,
    old_value: dict[str, object] | None = None,
    new_value: dict[str, object] | None = None,
    reason: str | None = None,
) -> None:
    session.add(
        SowAuditLog(
            tenant_id=ctx.tenant_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            old_value=old_value,
            new_value=new_value,
            reason=reason,
            actor_id=ctx.identity_id,
        )
    )


async def ensure_default_catalog(session: AsyncSession, ctx: TenantContext) -> None:
    existing = (
        await session.execute(
            select(SowMaster.id)
            .where(SowMaster.tenant_id == ctx.tenant_id, SowMaster.deleted_at.is_(None))
            .limit(1)
        )
    ).scalar_one_or_none()
    if existing is not None:
        return
    today = date.today()
    for name, phase, uom, target in DEFAULT_SOWS:
        sow = SowMaster(
            tenant_id=ctx.tenant_id,
            rcm_phase=phase,
            name=name,
            normalized_name=normalize_name(name),
            uom=uom,
            created_by=ctx.identity_id,
            updated_by=ctx.identity_id,
        )
        session.add(sow)
        await session.flush()
        session.add(
            SowTarget(
                tenant_id=ctx.tenant_id,
                sow_id=sow.id,
                rcm_client_id=None,
                hourly_target=target,
                effective_from=today,
                created_by=ctx.identity_id,
                updated_by=ctx.identity_id,
            )
        )
    await session.flush()


async def list_clients(session: AsyncSession, ctx: TenantContext) -> list[RcmClientResponse]:
    rows = (
        (
            await session.execute(
                select(RcmClient)
                .where(RcmClient.tenant_id == ctx.tenant_id, RcmClient.deleted_at.is_(None))
                .order_by(RcmClient.name)
            )
        )
        .scalars()
        .all()
    )
    return [RcmClientResponse(id=r.id, name=r.name, specialty=r.specialty, is_active=r.is_active) for r in rows]


async def create_client(session: AsyncSession, ctx: TenantContext, payload: RcmClientCreate) -> RcmClientResponse:
    grants = await load_actor_grants(session, ctx)
    if not has_capability_grant(grants, required_permission="production.catalog.global"):
        raise ForbiddenError("Only managers, HR, admin, or owner can manage RCM clients.")
    normalized = normalize_name(payload.name)
    dup = (
        await session.execute(
            select(RcmClient.id).where(
                RcmClient.tenant_id == ctx.tenant_id,
                RcmClient.normalized_name == normalized,
                RcmClient.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise ConflictError("An RCM client with this name already exists.", code="DUPLICATE_CLIENT")
    row = RcmClient(
        tenant_id=ctx.tenant_id,
        name=payload.name.strip(),
        normalized_name=normalized,
        specialty=payload.specialty.strip() if payload.specialty else None,
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(row)
    await session.flush()
    await _audit(
        session, ctx, entity_type="CLIENT", entity_id=row.id, action="CREATE", new_value={"name": row.name}
    )
    return RcmClientResponse(id=row.id, name=row.name, specialty=row.specialty, is_active=row.is_active)


async def list_sows(session: AsyncSession, ctx: TenantContext, query: str | None = None) -> list[SowResponse]:
    await ensure_default_catalog(session, ctx)
    stmt = select(SowMaster).where(SowMaster.tenant_id == ctx.tenant_id, SowMaster.deleted_at.is_(None))
    if query:
        stmt = stmt.where(SowMaster.normalized_name.contains(normalize_name(query)))
    rows = (await session.execute(stmt.order_by(SowMaster.name))).scalars().all()
    return [
        SowResponse(id=r.id, name=r.name, rcm_phase=r.rcm_phase, uom=r.uom, is_active=r.is_active) for r in rows
    ]


async def create_sow(session: AsyncSession, ctx: TenantContext, payload: SowCreate) -> SowResponse:
    grants = await load_actor_grants(session, ctx)
    if not has_capability_grant(grants, required_permission="production.catalog"):
        raise ForbiddenError("You cannot add SOWs.")
    normalized = normalize_name(payload.name)
    dup = (
        await session.execute(
            select(SowMaster.id).where(
                SowMaster.tenant_id == ctx.tenant_id,
                SowMaster.normalized_name == normalized,
                SowMaster.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise ConflictError("An SOW with this name already exists.", code="DUPLICATE_SOW")
    row = SowMaster(
        tenant_id=ctx.tenant_id,
        rcm_phase=payload.rcm_phase,
        name=payload.name.strip(),
        normalized_name=normalized,
        uom=payload.uom,
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(row)
    await session.flush()
    await _audit(session, ctx, entity_type="SOW", entity_id=row.id, action="CREATE", new_value={"name": row.name})
    return SowResponse(id=row.id, name=row.name, rcm_phase=row.rcm_phase, uom=row.uom, is_active=row.is_active)


async def archive_sow(session: AsyncSession, ctx: TenantContext, sow_id: uuid.UUID) -> SowResponse:
    grants = await load_actor_grants(session, ctx)
    if not has_capability_grant(grants, required_permission="production.catalog.global"):
        raise ForbiddenError("Only managers, HR, admin, or owner can archive an SOW.")
    row = (
        await session.execute(
            select(SowMaster).where(
                SowMaster.id == sow_id, SowMaster.tenant_id == ctx.tenant_id, SowMaster.deleted_at.is_(None)
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("SOW not found.")
    row.is_active = False
    row.updated_by = ctx.identity_id
    await _audit(
        session, ctx, entity_type="SOW", entity_id=row.id, action="ARCHIVE", old_value={"is_active": True}
    )
    return SowResponse(id=row.id, name=row.name, rcm_phase=row.rcm_phase, uom=row.uom, is_active=row.is_active)


async def _active_target(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    sow_id: uuid.UUID,
    rcm_client_id: uuid.UUID | None,
    work_date: date,
) -> SowTarget | None:
    rows = (
        (
            await session.execute(
                select(SowTarget).where(
                    SowTarget.tenant_id == tenant_id,
                    SowTarget.sow_id == sow_id,
                    SowTarget.deleted_at.is_(None),
                    SowTarget.effective_from <= work_date,
                    or_(SowTarget.effective_to.is_(None), SowTarget.effective_to >= work_date),
                )
            )
        )
        .scalars()
        .all()
    )
    client_match = next((r for r in rows if r.rcm_client_id == rcm_client_id and rcm_client_id is not None), None)
    if client_match is not None:
        return client_match
    return next((r for r in rows if r.rcm_client_id is None), None)


async def upsert_target(session: AsyncSession, ctx: TenantContext, payload: SowTargetUpsert) -> SowTargetResponse:
    grants = await load_actor_grants(session, ctx)
    if payload.rcm_client_id is None:
        if not has_capability_grant(grants, required_permission="production.catalog.global"):
            raise ForbiddenError("Only managers, HR, admin, or owner can edit global SOW targets.")
    elif not has_capability_grant(grants, required_permission="production.catalog"):
        raise ForbiddenError("You cannot edit SOW targets.")
    sow = (
        await session.execute(
            select(SowMaster).where(
                SowMaster.id == payload.sow_id,
                SowMaster.tenant_id == ctx.tenant_id,
                SowMaster.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if sow is None:
        raise NotFoundError("SOW not found.")
    current = await _active_target(
        session, ctx.tenant_id, payload.sow_id, payload.rcm_client_id, payload.effective_from
    )
    if current is not None and current.rcm_client_id == payload.rcm_client_id:
        if payload.effective_from <= current.effective_from:
            raise ConflictError("New target effective date must be after the current target start.")
        current.effective_to = payload.effective_from - timedelta(days=1)
        current.updated_by = ctx.identity_id
    row = SowTarget(
        tenant_id=ctx.tenant_id,
        sow_id=payload.sow_id,
        rcm_client_id=payload.rcm_client_id,
        hourly_target=payload.hourly_target,
        effective_from=payload.effective_from,
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(row)
    await session.flush()
    await _audit(
        session,
        ctx,
        entity_type="TARGET",
        entity_id=row.id,
        action="UPSERT",
        old_value={"hourly_target": str(current.hourly_target)} if current else None,
        new_value={"hourly_target": str(row.hourly_target), "effective_from": row.effective_from.isoformat()},
        reason=payload.reason,
    )
    return SowTargetResponse(
        id=row.id,
        sow_id=row.sow_id,
        rcm_client_id=row.rcm_client_id,
        hourly_target=row.hourly_target,
        effective_from=row.effective_from,
        effective_to=row.effective_to,
    )


async def list_targets(
    session: AsyncSession, ctx: TenantContext, sow_id: uuid.UUID | None = None
) -> list[SowTargetResponse]:
    stmt = select(SowTarget).where(SowTarget.tenant_id == ctx.tenant_id, SowTarget.deleted_at.is_(None))
    if sow_id is not None:
        stmt = stmt.where(SowTarget.sow_id == sow_id)
    rows = (await session.execute(stmt.order_by(SowTarget.effective_from.desc()))).scalars().all()
    return [
        SowTargetResponse(
            id=r.id,
            sow_id=r.sow_id,
            rcm_client_id=r.rcm_client_id,
            hourly_target=r.hourly_target,
            effective_from=r.effective_from,
            effective_to=r.effective_to,
        )
        for r in rows
    ]


async def assign_sow(
    session: AsyncSession, ctx: TenantContext, payload: SowAssignmentCreate
) -> SowAssignmentResponse:
    emp = await _employee_by_ref(session, ctx.tenant_id, payload.employee_id)
    await _require_access(session, ctx, emp, "production.assign")
    sow = (
        await session.execute(
            select(SowMaster).where(
                SowMaster.id == payload.sow_id,
                SowMaster.tenant_id == ctx.tenant_id,
                SowMaster.deleted_at.is_(None),
                SowMaster.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if sow is None:
        raise NotFoundError("SOW not found.")
    row = (
        await session.execute(
            select(EmployeeSowAssignment).where(
                EmployeeSowAssignment.tenant_id == ctx.tenant_id,
                EmployeeSowAssignment.employee_id == emp.id,
                EmployeeSowAssignment.sow_id == sow.id,
                EmployeeSowAssignment.deleted_at.is_(None),
                EmployeeSowAssignment.effective_from <= payload.effective_from,
                or_(
                    EmployeeSowAssignment.effective_to.is_(None),
                    EmployeeSowAssignment.effective_to >= payload.effective_from,
                ),
            )
        )
    ).scalars().first()
    if row is None:
        row = EmployeeSowAssignment(
            tenant_id=ctx.tenant_id,
            employee_id=emp.id,
            sow_id=sow.id,
            rcm_client_id=payload.rcm_client_id,
            is_primary=payload.is_primary,
            effective_from=payload.effective_from,
            effective_to=payload.effective_to,
            created_by=ctx.identity_id,
            updated_by=ctx.identity_id,
        )
        session.add(row)
        await session.flush()
    target = await _active_target(session, ctx.tenant_id, sow.id, payload.rcm_client_id, payload.effective_from)
    return SowAssignmentResponse(
        id=row.id,
        employee_id=row.employee_id,
        sow_id=row.sow_id,
        sow_name=sow.name,
        rcm_client_id=row.rcm_client_id,
        is_primary=row.is_primary,
        effective_from=row.effective_from,
        effective_to=row.effective_to,
        hourly_target=target.hourly_target if target else None,
        uom=sow.uom,
    )


async def list_assignments(
    session: AsyncSession, ctx: TenantContext, employee_id: uuid.UUID, work_date: date
) -> list[SowAssignmentResponse]:
    emp = await _employee(session, ctx.tenant_id, employee_id)
    await _require_access(session, ctx, emp, "production.view")
    rows = (
        await session.execute(
            select(EmployeeSowAssignment, SowMaster)
            .join(
                SowMaster,
                (SowMaster.id == EmployeeSowAssignment.sow_id)
                & (SowMaster.tenant_id == EmployeeSowAssignment.tenant_id),
            )
            .where(
                EmployeeSowAssignment.tenant_id == ctx.tenant_id,
                EmployeeSowAssignment.employee_id == employee_id,
                EmployeeSowAssignment.deleted_at.is_(None),
                EmployeeSowAssignment.effective_from <= work_date,
                or_(EmployeeSowAssignment.effective_to.is_(None), EmployeeSowAssignment.effective_to >= work_date),
            )
        )
    ).all()
    out: list[SowAssignmentResponse] = []
    for assign, sow in rows:
        target = await _active_target(session, ctx.tenant_id, sow.id, assign.rcm_client_id, work_date)
        out.append(
            SowAssignmentResponse(
                id=assign.id,
                employee_id=assign.employee_id,
                sow_id=assign.sow_id,
                sow_name=sow.name,
                rcm_client_id=assign.rcm_client_id,
                is_primary=assign.is_primary,
                effective_from=assign.effective_from,
                effective_to=assign.effective_to,
                hourly_target=target.hourly_target if target else None,
                uom=sow.uom,
            )
        )
    return out


async def production_is_locked(
    session: AsyncSession, *, tenant_id: uuid.UUID, employee: Employee, work_date: date
) -> bool:
    daily = (
        await session.execute(
            select(AttendanceDaily).where(
                AttendanceDaily.tenant_id == tenant_id,
                AttendanceDaily.employee_id == employee.id,
                AttendanceDaily.work_date == work_date,
            )
        )
    ).scalar_one_or_none()
    if daily is not None and daily.is_locked:
        return True
    if employee.pay_group_id is None:
        return False
    run = (
        await session.execute(
            select(PayrollRun.id).where(
                PayrollRun.tenant_id == tenant_id,
                PayrollRun.legal_entity_id == employee.legal_entity_id,
                PayrollRun.pay_group_id == employee.pay_group_id,
                PayrollRun.pay_year == work_date.year,
                PayrollRun.pay_month == work_date.month,
                PayrollRun.is_dry_run.is_(False),
                PayrollRun.status.in_(LOCKED_PAYROLL_STATUSES),
            )
        )
    ).scalar_one_or_none()
    return run is not None


async def _leave_fraction(
    session: AsyncSession, tenant_id: uuid.UUID, employee_id: uuid.UUID, work_date: date
) -> Decimal:
    rows = (
        (
            await session.execute(
                select(LeaveRequest).where(
                    LeaveRequest.tenant_id == tenant_id,
                    LeaveRequest.employee_id == employee_id,
                    LeaveRequest.status == "approved",
                    LeaveRequest.start_date <= work_date,
                    LeaveRequest.end_date >= work_date,
                    LeaveRequest.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    total = Decimal("0.00")
    for req in rows:
        total += leave_fraction_on_date(
            work_date=work_date,
            start_date=req.start_date,
            end_date=req.end_date,
            start_session=req.start_session,
            end_session=req.end_session,
            is_half_day=req.is_half_day,
        )
    return min(total, Decimal("1.00"))


async def _scheduled_work_day(
    session: AsyncSession, tenant_id: uuid.UUID, employee: Employee, work_date: date
) -> bool:
    holiday = (
        await session.execute(
            select(HolidayCalendar.id).where(
                HolidayCalendar.tenant_id == tenant_id,
                HolidayCalendar.holiday_date == work_date,
                HolidayCalendar.deleted_at.is_(None),
                (HolidayCalendar.branch_id == employee.branch_id) | (HolidayCalendar.branch_id.is_(None)),
            )
        )
    ).scalar_one_or_none()
    if holiday is not None:
        return False
    policies = (
        (
            await session.execute(
                select(AttendancePolicy).where(
                    AttendancePolicy.tenant_id == tenant_id, AttendancePolicy.deleted_at.is_(None)
                )
            )
        )
        .scalars()
        .all()
    )
    policy = resolve_effective_policy(
        list(policies), employee_id=employee.id, dept_id=employee.dept_id, branch_id=employee.branch_id
    )
    weekly = policy.weekly_off_jsonb if policy else {"days": ["SUN"]}
    _shift, roster_off = await resolve_shift_for_date(
        session, tenant_id=tenant_id, employee=employee, work_date=work_date
    )
    if roster_off or is_weekly_off(work_date, weekly):
        return False
    return True


async def _duty_punches(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    employee: Employee,
    branch: Branch,
    work_date: date,
    shift: Shift | None,
) -> list[AttendancePunch]:
    tz = ZoneInfo(branch.timezone or "Asia/Kolkata")
    window_start = datetime.combine(work_date - timedelta(days=1), datetime.min.time(), tzinfo=tz).astimezone(UTC)
    window_end = datetime.combine(work_date + timedelta(days=2), datetime.max.time(), tzinfo=tz).astimezone(UTC)
    punches = (
        (
            await session.execute(
                select(AttendancePunch).where(
                    AttendancePunch.tenant_id == tenant_id,
                    AttendancePunch.employee_id == employee.id,
                    AttendancePunch.punch_time_utc >= window_start,
                    AttendancePunch.punch_time_utc <= window_end,
                )
            )
        )
        .scalars()
        .all()
    )
    window = None
    if shift is not None:
        window = duty_window(
            work_date=work_date,
            shift_start=shift.start_time,
            shift_end=shift.end_time,
            early_in_mins=shift.early_in_mins,
            late_out_mins=shift.late_out_mins,
            tz=tz,
        )
    matched: list[AttendancePunch] = []
    for punch in punches:
        if punch.work_date is not None:
            if punch.work_date == work_date:
                matched.append(punch)
            continue
        local_dt = punch.punch_time_utc.astimezone(tz)
        if window is not None and window_contains(local_dt, window):
            matched.append(punch)
        elif window is None and local_dt.date() == work_date:
            matched.append(punch)
    return matched


async def recompute_sheet(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    employee: Employee,
    work_date: date,
    sheet: DailyProductionSheet | None = None,
) -> DailyProductionSheet | None:
    if sheet is None:
        sheet = (
            await session.execute(
                select(DailyProductionSheet).where(
                    DailyProductionSheet.tenant_id == tenant_id,
                    DailyProductionSheet.employee_id == employee.id,
                    DailyProductionSheet.work_date == work_date,
                    DailyProductionSheet.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
    if sheet is None:
        return None
    if sheet.status == "APPROVED" and sheet.is_payroll_locked:
        return sheet

    branch = (
        await session.execute(select(Branch).where(Branch.id == employee.branch_id, Branch.tenant_id == tenant_id))
    ).scalar_one()
    shift, _off = await resolve_shift_for_date(
        session, tenant_id=tenant_id, employee=employee, work_date=work_date
    )
    punches = await _duty_punches(
        session, tenant_id=tenant_id, employee=employee, branch=branch, work_date=work_date, shift=shift
    )
    punch_times = [p.punch_time_utc for p in punches]
    has_out = any(p.punch_type == "out" for p in punches) or len(punch_times) >= 2
    duration = (
        shift_duration_mins(shift.start_time, shift.end_time)
        if shift
        else shift_duration_mins(time(9, 30), time(18, 30))
    )
    now = datetime.now(UTC)
    if has_out:
        worked = first_last_span_mins(punch_times)
        provisional = False
    else:
        first_in = min(punch_times) if punch_times else None
        worked = provisional_elapsed_mins(first_in=first_in, now=now, shift_duration=duration)
        provisional = True

    breaks = (
        (
            await session.execute(
                select(EmployeeBreak).where(
                    EmployeeBreak.tenant_id == tenant_id,
                    EmployeeBreak.employee_id == employee.id,
                    EmployeeBreak.work_date == work_date,
                    EmployeeBreak.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    break_seconds = 0
    for br in breaks:
        if br.duration_seconds is not None:
            break_seconds += br.duration_seconds
        elif br.ended_at is None:
            break_seconds += max(0, int((now - br.started_at).total_seconds()))
    break_mins = break_minutes_from_seconds(break_seconds)

    aux_rows = (
        (
            await session.execute(
                select(DailyAuxLog).where(
                    DailyAuxLog.tenant_id == tenant_id,
                    DailyAuxLog.sheet_id == sheet.id,
                    DailyAuxLog.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    use_approved_only = sheet.status in {"SUBMITTED", "APPROVED"}
    training = 0
    downtime = 0
    for aux in aux_rows:
        if aux.status == "REJECTED":
            continue
        if use_approved_only and sheet.status == "APPROVED" and aux.status != "APPROVED":
            continue
        if aux.aux_type == "TRAINING":
            training += aux.minutes
        else:
            downtime += aux.minutes

    items = (
        (
            await session.execute(
                select(DailyProductionItem).where(
                    DailyProductionItem.tenant_id == tenant_id,
                    DailyProductionItem.sheet_id == sheet.id,
                    DailyProductionItem.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    earned_total = Decimal("0.00")
    for item in items:
        qty = (
            item.approved_qty
            if item.approved_qty is not None
            else max(Decimal("0.00"), item.submitted_qty - item.rejected_qty)
        )
        item.earned_mins = earned_mins(qty, item.target_snapshot)
        earned_total += item.earned_mins

    leave_frac = await _leave_fraction(session, tenant_id, employee.id, work_date)
    scheduled = await _scheduled_work_day(session, tenant_id, employee, work_date)
    expected = expected_net_mins(
        shift_start=shift.start_time if shift else None,
        shift_end=shift.end_time if shift else None,
        standard_break_mins=shift.standard_break_mins if shift else DEFAULT_STANDARD_BREAK_MINS,
        leave_fraction=leave_frac,
        scheduled_work_day=scheduled,
    )
    metrics = compute_production_metrics(
        worked_mins=worked,
        break_mins=break_mins,
        training_mins=training,
        downtime_mins=downtime,
        earned_total=earned_total,
        expected_net=expected,
        is_provisional=provisional,
        scheduled_work_day=scheduled and leave_frac < Decimal("1.00"),
        has_work=worked > 0 or earned_total > 0,
    )
    locked = await production_is_locked(session, tenant_id=tenant_id, employee=employee, work_date=work_date)
    sheet.shift_id = shift.id if shift else None
    sheet.unassigned_shift = shift is None
    sheet.worked_mins = metrics.worked_mins
    sheet.break_mins = metrics.break_mins
    sheet.training_mins = metrics.training_mins
    sheet.downtime_mins = metrics.downtime_mins
    sheet.net_productive_mins = metrics.net_productive_mins
    sheet.total_earned_mins = metrics.total_earned_mins
    sheet.expected_net_mins = metrics.expected_net_mins
    sheet.raw_efficiency_pct = metrics.raw_efficiency_pct
    sheet.adjusted_efficiency_pct = metrics.adjusted_efficiency_pct
    sheet.utilization_pct = metrics.utilization_pct
    sheet.is_provisional = metrics.is_provisional
    sheet.day_tag = metrics.day_tag
    sheet.is_payroll_locked = locked
    await session.flush()
    return sheet


async def recompute_sheet_if_exists(
    session: AsyncSession, *, tenant_id: uuid.UUID, employee: Employee, work_date: date
) -> None:
    await recompute_sheet(session, tenant_id=tenant_id, employee=employee, work_date=work_date)


async def _resolve_duty_date(
    session: AsyncSession, ctx: TenantContext, employee: Employee, work_date: date | None
) -> tuple[date, Shift | None]:
    branch = (
        await session.execute(
            select(Branch).where(Branch.id == employee.branch_id, Branch.tenant_id == ctx.tenant_id)
        )
    ).scalar_one()
    if work_date is None:
        resolved, shift, _tz = await resolve_active_duty(
            session, tenant_id=ctx.tenant_id, employee=employee, branch=branch
        )
        return resolved, shift
    shift, _off = await resolve_shift_for_date(
        session, tenant_id=ctx.tenant_id, employee=employee, work_date=work_date
    )
    return work_date, shift


async def _sheet_response(
    session: AsyncSession, ctx: TenantContext, sheet: DailyProductionSheet, employee: Employee
) -> ProductionSheetResponse:
    items = (
        await session.execute(
            select(DailyProductionItem, SowMaster)
            .join(
                SowMaster,
                (SowMaster.id == DailyProductionItem.sow_id)
                & (SowMaster.tenant_id == DailyProductionItem.tenant_id),
            )
            .where(
                DailyProductionItem.tenant_id == ctx.tenant_id,
                DailyProductionItem.sheet_id == sheet.id,
                DailyProductionItem.deleted_at.is_(None),
            )
        )
    ).all()
    aux = (
        (
            await session.execute(
                select(DailyAuxLog).where(
                    DailyAuxLog.tenant_id == ctx.tenant_id,
                    DailyAuxLog.sheet_id == sheet.id,
                    DailyAuxLog.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    shift_name = None
    if sheet.shift_id is not None:
        shift_name = (
            await session.execute(
                select(Shift.name).where(Shift.id == sheet.shift_id, Shift.tenant_id == ctx.tenant_id)
            )
        ).scalar_one_or_none()
    assigned = await list_assignments(session, ctx, employee.id, sheet.work_date)
    seen_sows: set[uuid.UUID] = set()
    unique_assigned = []
    for item in assigned:
        if item.sow_id in seen_sows:
            continue
        seen_sows.add(item.sow_id)
        unique_assigned.append(item)
    assigned = unique_assigned
    return ProductionSheetResponse(
        id=sheet.id,
        employee_id=sheet.employee_id,
        employee_name=f"{employee.first_name} {employee.last_name}".strip(),
        work_date=sheet.work_date,
        shift_id=sheet.shift_id,
        shift_name=shift_name,
        worked_mins=sheet.worked_mins,
        break_mins=sheet.break_mins,
        training_mins=sheet.training_mins,
        downtime_mins=sheet.downtime_mins,
        net_productive_mins=sheet.net_productive_mins,
        total_earned_mins=sheet.total_earned_mins,
        expected_net_mins=sheet.expected_net_mins,
        raw_efficiency_pct=sheet.raw_efficiency_pct,
        adjusted_efficiency_pct=sheet.adjusted_efficiency_pct,
        utilization_pct=sheet.utilization_pct,
        is_provisional=sheet.is_provisional,
        unassigned_shift=sheet.unassigned_shift,
        remarks=sheet.remarks,
        status=sheet.status,
        is_payroll_locked=sheet.is_payroll_locked,
        day_tag=sheet.day_tag,
        remarks_required=remarks_required(
            is_provisional=sheet.is_provisional,
            net_productive_mins=sheet.net_productive_mins,
            expected_net=sheet.expected_net_mins,
        ),
        items=[
            ProductionItemResponse(
                id=item.id,
                sow_id=item.sow_id,
                sow_name=sow.name,
                rcm_client_id=item.rcm_client_id,
                target_snapshot=item.target_snapshot,
                submitted_qty=item.submitted_qty,
                rejected_qty=item.rejected_qty,
                approved_qty=item.approved_qty,
                earned_mins=item.earned_mins,
                uom=sow.uom,
            )
            for item, sow in items
        ],
        aux_logs=[
            AuxLogResponse(
                id=row.id,
                aux_type=row.aux_type,
                reason_code=row.reason_code,
                minutes=row.minutes,
                start_time=row.start_time,
                end_time=row.end_time,
                ticket_ref=row.ticket_ref,
                status=row.status,
            )
            for row in aux
        ],
        assigned_sows=assigned,
    )


async def get_or_create_sheet(
    session: AsyncSession, ctx: TenantContext, *, employee_id: uuid.UUID | None, work_date: date | None
) -> ProductionSheetResponse:
    actor = await _actor_employee(session, ctx)
    employee = actor if employee_id is None else await _employee(session, ctx.tenant_id, employee_id)
    await _require_access(session, ctx, employee, "production.view")
    duty_date, shift = await _resolve_duty_date(session, ctx, employee, work_date)
    sheet = (
        await session.execute(
            select(DailyProductionSheet).where(
                DailyProductionSheet.tenant_id == ctx.tenant_id,
                DailyProductionSheet.employee_id == employee.id,
                DailyProductionSheet.work_date == duty_date,
                DailyProductionSheet.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if sheet is None:
        if employee.id != actor.id:
            raise NotFoundError("No production sheet exists for this duty date.")
        sheet = DailyProductionSheet(
            tenant_id=ctx.tenant_id,
            employee_id=employee.id,
            work_date=duty_date,
            shift_id=shift.id if shift else None,
            unassigned_shift=shift is None,
            created_by=ctx.identity_id,
            updated_by=ctx.identity_id,
        )
        session.add(sheet)
        await session.flush()
    await recompute_sheet(session, tenant_id=ctx.tenant_id, employee=employee, work_date=duty_date, sheet=sheet)
    return await _sheet_response(session, ctx, sheet, employee)


def _validate_aux_against_breaks(aux_logs: list, breaks: list[EmployeeBreak]) -> None:
    if not breaks:
        return
    for aux in aux_logs:
        if aux.start_time is None or aux.end_time is None:
            raise ValidationError(
                "Training and downtime need start and end times when breaks exist on this duty date.",
                code="AUX_TIMESTAMPS_REQUIRED",
            )
        for br in breaks:
            br_end = br.ended_at or datetime.now(UTC)
            if intervals_overlap(aux.start_time, aux.end_time, br.started_at, br_end):
                raise ValidationError(
                    "Training or downtime cannot overlap a recorded break.",
                    code="AUX_OVERLAPS_BREAK",
                )


async def save_sheet(
    session: AsyncSession, ctx: TenantContext, payload: ProductionSheetSave
) -> ProductionSheetResponse:
    employee = await _actor_employee(session, ctx)
    duty_date, shift = await _resolve_duty_date(session, ctx, employee, payload.work_date)
    if await production_is_locked(session, tenant_id=ctx.tenant_id, employee=employee, work_date=duty_date):
        raise ConflictError("Production for this duty date is locked for payroll.", code="PRODUCTION_LOCKED")
    sheet_resp = await get_or_create_sheet(session, ctx, employee_id=employee.id, work_date=duty_date)
    sheet = (
        await session.execute(
            select(DailyProductionSheet).where(
                DailyProductionSheet.id == sheet_resp.id, DailyProductionSheet.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one()
    if sheet.status == "APPROVED":
        raise ConflictError("Approved production sheets cannot be edited.", code="SHEET_APPROVED")

    breaks = (
        (
            await session.execute(
                select(EmployeeBreak).where(
                    EmployeeBreak.tenant_id == ctx.tenant_id,
                    EmployeeBreak.employee_id == employee.id,
                    EmployeeBreak.work_date == duty_date,
                    EmployeeBreak.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    _validate_aux_against_breaks(payload.aux_logs, list(breaks))

    existing_items = (
        (
            await session.execute(
                select(DailyProductionItem).where(
                    DailyProductionItem.tenant_id == ctx.tenant_id,
                    DailyProductionItem.sheet_id == sheet.id,
                    DailyProductionItem.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    for item in existing_items:
        item.deleted_at = datetime.now(UTC)
    existing_aux = (
        (
            await session.execute(
                select(DailyAuxLog).where(
                    DailyAuxLog.tenant_id == ctx.tenant_id,
                    DailyAuxLog.sheet_id == sheet.id,
                    DailyAuxLog.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    for aux in existing_aux:
        aux.deleted_at = datetime.now(UTC)

    assigned_ids = {
        row.sow_id
        for row in (
            await session.execute(
                select(EmployeeSowAssignment).where(
                    EmployeeSowAssignment.tenant_id == ctx.tenant_id,
                    EmployeeSowAssignment.employee_id == employee.id,
                    EmployeeSowAssignment.deleted_at.is_(None),
                    EmployeeSowAssignment.effective_from <= duty_date,
                    or_(
                        EmployeeSowAssignment.effective_to.is_(None),
                        EmployeeSowAssignment.effective_to >= duty_date,
                    ),
                )
            )
        )
        .scalars()
        .all()
    }
    for line in payload.items:
        if assigned_ids and line.sow_id not in assigned_ids:
            raise ValidationError("Production lines must use SOWs assigned to you for this duty date.")
        target = await _active_target(session, ctx.tenant_id, line.sow_id, line.rcm_client_id, duty_date)
        if target is None:
            raise ValidationError("No effective hourly target exists for this SOW.", code="TARGET_MISSING")
        session.add(
            DailyProductionItem(
                tenant_id=ctx.tenant_id,
                sheet_id=sheet.id,
                sow_id=line.sow_id,
                rcm_client_id=line.rcm_client_id,
                target_snapshot=target.hourly_target,
                submitted_qty=line.submitted_qty,
                created_by=ctx.identity_id,
                updated_by=ctx.identity_id,
            )
        )
    for aux_in in payload.aux_logs:
        minutes = aux_in.minutes
        if aux_in.start_time and aux_in.end_time:
            try:
                minutes = aux_minutes_from_window(aux_in.start_time, aux_in.end_time)
            except ValueError as exc:
                raise ValidationError(str(exc), code="INVALID_AUX_WINDOW") from exc
        session.add(
            DailyAuxLog(
                tenant_id=ctx.tenant_id,
                sheet_id=sheet.id,
                aux_type=aux_in.aux_type,
                reason_code=aux_in.reason_code,
                minutes=minutes,
                start_time=aux_in.start_time,
                end_time=aux_in.end_time,
                ticket_ref=aux_in.ticket_ref,
                status="PENDING",
                created_by=ctx.identity_id,
                updated_by=ctx.identity_id,
            )
        )
    await session.flush()
    await recompute_sheet(session, tenant_id=ctx.tenant_id, employee=employee, work_date=duty_date, sheet=sheet)
    try:
        sheet.remarks = validate_remarks(
            remarks=payload.remarks,
            required=payload.submit
            and remarks_required(
                is_provisional=sheet.is_provisional,
                net_productive_mins=sheet.net_productive_mins,
                expected_net=sheet.expected_net_mins,
            ),
        )
    except ValueError as exc:
        raise ValidationError(str(exc), code="INVALID_REMARKS") from exc
    if payload.submit:
        sheet.status = "SUBMITTED"
    elif sheet.status == "REJECTED":
        sheet.status = "DRAFT"
    sheet.updated_by = ctx.identity_id
    await session.flush()
    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="production.sheet.submitted" if payload.submit else "production.sheet.saved",
        entity_type="daily_production_sheet",
        entity_id=sheet.id,
        after_jsonb={"work_date": duty_date.isoformat(), "status": sheet.status},
    )
    return await _sheet_response(session, ctx, sheet, employee)


async def decide_sheet(
    session: AsyncSession, ctx: TenantContext, sheet_id: uuid.UUID, payload: ProductionDecisionRequest
) -> ProductionSheetResponse:
    sheet = (
        await session.execute(
            select(DailyProductionSheet).where(
                DailyProductionSheet.id == sheet_id,
                DailyProductionSheet.tenant_id == ctx.tenant_id,
                DailyProductionSheet.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if sheet is None:
        raise NotFoundError("Production sheet not found.")
    employee = await _employee(session, ctx.tenant_id, sheet.employee_id)
    await _require_access(session, ctx, employee, "production.approve")
    actor = await _actor_employee(session, ctx)
    if actor.id == employee.id:
        raise ForbiddenError("You cannot approve your own production sheet.")
    await recompute_sheet(
        session, tenant_id=ctx.tenant_id, employee=employee, work_date=sheet.work_date, sheet=sheet
    )
    if sheet.is_provisional:
        raise ConflictError(
            "Provisional sheets cannot be approved until OUT is recorded.", code="SHEET_PROVISIONAL"
        )
    if sheet.is_payroll_locked:
        raise ConflictError("Production for this duty date is locked for payroll.", code="PRODUCTION_LOCKED")
    if sheet.status != "SUBMITTED":
        raise ConflictError("Only submitted sheets can be approved or rejected.")

    items = (
        (
            await session.execute(
                select(DailyProductionItem).where(
                    DailyProductionItem.tenant_id == ctx.tenant_id,
                    DailyProductionItem.sheet_id == sheet.id,
                    DailyProductionItem.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    rejected_by_id = {row.item_id: row.rejected_qty for row in payload.items}
    for item in items:
        rejected = rejected_by_id.get(item.id, Decimal("0.00"))
        if rejected > item.submitted_qty:
            raise ValidationError("Rejected quantity cannot exceed submitted quantity.")
        item.rejected_qty = rejected
        item.approved_qty = item.submitted_qty - rejected if payload.approved else Decimal("0.00")
        item.updated_by = ctx.identity_id

    aux_rows = (
        (
            await session.execute(
                select(DailyAuxLog).where(
                    DailyAuxLog.tenant_id == ctx.tenant_id,
                    DailyAuxLog.sheet_id == sheet.id,
                    DailyAuxLog.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    aux_decision = {row.aux_id: row.approved for row in payload.aux_logs}
    for aux in aux_rows:
        approved_aux = aux_decision.get(aux.id, payload.approved)
        aux.status = "APPROVED" if approved_aux and payload.approved else "REJECTED"
        aux.updated_by = ctx.identity_id

    sheet.status = "APPROVED" if payload.approved else "REJECTED"
    sheet.approved_by = ctx.identity_id if payload.approved else None
    sheet.approved_at = datetime.now(UTC) if payload.approved else None
    sheet.updated_by = ctx.identity_id
    await session.flush()
    await recompute_sheet(
        session, tenant_id=ctx.tenant_id, employee=employee, work_date=sheet.work_date, sheet=sheet
    )
    return await _sheet_response(session, ctx, sheet, employee)


async def team_dashboard(
    session: AsyncSession, ctx: TenantContext, work_date: date | None
) -> TeamDashboardResponse:
    actor = await _actor_employee(session, ctx)
    duty_date, _shift = await _resolve_duty_date(session, ctx, actor, work_date)
    visible = await list_visible_employee_ids(session, ctx, "production.view")
    visible.discard(actor.id)
    if not visible:
        visible = await list_visible_employee_ids(session, ctx, "production.approve")
        visible.discard(actor.id)
    employees = (
        (
            await session.execute(
                select(Employee).where(
                    Employee.tenant_id == ctx.tenant_id, Employee.id.in_(visible or {uuid.uuid4()})
                )
            )
        )
        .scalars()
        .all()
    )
    rows: list[TeamDashboardRow] = []
    adj: list[Decimal] = []
    util: list[Decimal] = []
    for emp in employees:
        sheet = (
            await session.execute(
                select(DailyProductionSheet).where(
                    DailyProductionSheet.tenant_id == ctx.tenant_id,
                    DailyProductionSheet.employee_id == emp.id,
                    DailyProductionSheet.work_date == duty_date,
                    DailyProductionSheet.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if sheet is None:
            continue
        await recompute_sheet(session, tenant_id=ctx.tenant_id, employee=emp, work_date=duty_date, sheet=sheet)
        rows.append(
            TeamDashboardRow(
                sheet_id=sheet.id,
                employee_id=emp.id,
                employee_name=f"{emp.first_name} {emp.last_name}".strip(),
                work_date=duty_date,
                status=sheet.status,
                is_provisional=sheet.is_provisional,
                net_productive_mins=sheet.net_productive_mins,
                adjusted_efficiency_pct=sheet.adjusted_efficiency_pct,
                utilization_pct=sheet.utilization_pct,
                day_tag=sheet.day_tag,
                unassigned_shift=sheet.unassigned_shift,
            )
        )
        if sheet.day_tag == "NONE" and sheet.adjusted_efficiency_pct is not None:
            adj.append(sheet.adjusted_efficiency_pct)
        if sheet.day_tag == "NONE" and sheet.utilization_pct is not None:
            util.append(sheet.utilization_pct)
    team_adj = (sum(adj) / Decimal(len(adj))).quantize(Decimal("0.01")) if adj else None
    team_util = (sum(util) / Decimal(len(util))).quantize(Decimal("0.01")) if util else None
    return TeamDashboardResponse(
        work_date=duty_date,
        rows=rows,
        team_adjusted_efficiency_pct=team_adj,
        team_utilization_pct=team_util,
    )


async def list_audit(session: AsyncSession, ctx: TenantContext) -> list[SowAuditResponse]:
    grants = await load_actor_grants(session, ctx)
    if not has_capability_grant(grants, required_permission="production.audit"):
        raise ForbiddenError("You cannot view SOW audit logs.")
    rows = (
        (
            await session.execute(
                select(SowAuditLog)
                .where(SowAuditLog.tenant_id == ctx.tenant_id)
                .order_by(SowAuditLog.created_at.desc())
                .limit(200)
            )
        )
        .scalars()
        .all()
    )
    return [
        SowAuditResponse(
            id=r.id,
            entity_type=r.entity_type,
            entity_id=r.entity_id,
            action=r.action,
            old_value=r.old_value,
            new_value=r.new_value,
            reason=r.reason,
            created_at=r.created_at,
        )
        for r in rows
    ]


async def require_sheet_for_od(
    session: AsyncSession, *, tenant_id: uuid.UUID, employee_id: uuid.UUID, work_date: date
) -> None:
    sheet = (
        await session.execute(
            select(DailyProductionSheet.id).where(
                DailyProductionSheet.tenant_id == tenant_id,
                DailyProductionSheet.employee_id == employee_id,
                DailyProductionSheet.work_date == work_date,
                DailyProductionSheet.status.in_(["SUBMITTED", "APPROVED"]),
                DailyProductionSheet.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if sheet is None:
        raise ConflictError(
            "Approved on-duty requires a submitted production sheet for that duty date.",
            code="OD_PRODUCTION_REQUIRED",
        )
