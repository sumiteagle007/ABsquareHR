"""Leave management service: Indian defaults, previews, ACID requests, cancellation & adjustments."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.attendance.engine import resolve_effective_policy
from src.attendance.models import AttendanceDaily, AttendancePolicy, HolidayCalendar
from src.core.database import TenantContext
from src.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from src.employees.models import Employee
from src.identity.dependencies import actor_can_access_employee
from src.identity.service import write_audit_log
from src.leave.engine import (
    calculate_leave_chargeable_days,
    leave_sessions_overlap,
    normalize_leave_sessions,
    validate_leave_eligibility,
)
from src.leave.ledger import LeaveLedgerService, compute_available_balance
from src.leave.models import LeaveBalance, LeaveLedger, LeaveRequest, LeaveType
from src.leave.schemas import (
    LeaveAdjustmentRequest,
    LeaveBalanceResponse,
    LeaveLedgerEntryResponse,
    LeavePreviewRequest,
    LeavePreviewResponse,
    LeaveRequestCreate,
    LeaveRequestResponse,
    LeaveTypeCreateRequest,
    LeaveTypeResponse,
)
from src.workflows.service import cancel_approval_instance, start_approval_instance

INDIA_DEFAULT_LEAVE_TYPES: tuple[dict[str, Any], ...] = (
    {
        "code": "CL",
        "name": "Casual Leave",
        "is_paid": True,
        "annual_entitlement": Decimal("12.00"),
        "accrual_mode": "monthly_pro_rata",
        "sandwich_enabled": False,
        "carry_forward_cap": Decimal("0.00"),
        "encashable": False,
    },
    {
        "code": "SL",
        "name": "Sick Leave",
        "is_paid": True,
        "annual_entitlement": Decimal("6.00"),
        "accrual_mode": "monthly_pro_rata",
        "sandwich_enabled": False,
        "carry_forward_cap": Decimal("0.00"),
        "encashable": False,
        "requires_attachment_after_days": Decimal("2.00"),
    },
    {
        "code": "EL",
        "name": "Earned / Privilege Leave",
        "is_paid": True,
        "annual_entitlement": Decimal("15.00"),
        "accrual_mode": "monthly_pro_rata",
        "sandwich_enabled": True,
        "carry_forward_cap": Decimal("30.00"),
        "encashable": True,
        "eligibility_jsonb": {"exclude_probation": True},
    },
    {
        "code": "COFF",
        "name": "Compensatory Off",
        "is_paid": True,
        "annual_entitlement": Decimal("0.00"),
        "accrual_mode": "none",
        "comp_off_expiry_days": 60,
    },
    {
        "code": "ML",
        "name": "Maternity Leave",
        "is_paid": True,
        "annual_entitlement": Decimal("182.00"),
        "accrual_mode": "upfront",
        "eligibility_jsonb": {"genders": ["female"], "min_tenure_days": 80},
    },
    {
        "code": "PL",
        "name": "Paternity Leave",
        "is_paid": True,
        "annual_entitlement": Decimal("5.00"),
        "accrual_mode": "upfront",
        "eligibility_jsonb": {"genders": ["male"]},
    },
    {
        "code": "LWP",
        "name": "Leave Without Pay",
        "is_paid": False,
        "annual_entitlement": Decimal("0.00"),
        "accrual_mode": "none",
        "sandwich_enabled": True,
    },
)


def _to_leave_type_resp(lt: LeaveType) -> LeaveTypeResponse:
    return LeaveTypeResponse(
        id=lt.id,
        code=lt.code,
        name=lt.name,
        is_paid=lt.is_paid,
        annual_entitlement=lt.annual_entitlement,
        accrual_mode=lt.accrual_mode,
        sandwich_enabled=lt.sandwich_enabled,
        carry_forward_cap=lt.carry_forward_cap,
        encashable=lt.encashable,
        requires_attachment_after_days=lt.requires_attachment_after_days,
    )


async def list_leave_types(session: AsyncSession, ctx: TenantContext) -> list[LeaveTypeResponse]:
    rows = (
        (
            await session.execute(
                select(LeaveType)
                .where(LeaveType.tenant_id == ctx.tenant_id, LeaveType.deleted_at.is_(None))
                .order_by(LeaveType.code)
            )
        )
        .scalars()
        .all()
    )
    return [_to_leave_type_resp(r) for r in rows]


async def create_leave_type(
    session: AsyncSession, ctx: TenantContext, payload: LeaveTypeCreateRequest
) -> LeaveTypeResponse:
    code = payload.code.strip().upper()
    existing = (
        await session.execute(
            select(LeaveType).where(LeaveType.tenant_id == ctx.tenant_id, LeaveType.code == code)
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(f"Leave type '{code}' already exists.", code="DUPLICATE_LEAVE_TYPE")

    lt = LeaveType(
        tenant_id=ctx.tenant_id,
        code=code,
        name=payload.name.strip(),
        is_paid=payload.is_paid,
        annual_entitlement=payload.annual_entitlement,
        accrual_mode=payload.accrual_mode,
        eligibility_jsonb=payload.eligibility_jsonb,
        sandwich_enabled=payload.sandwich_enabled,
        carry_forward_cap=payload.carry_forward_cap,
        encashable=payload.encashable,
        requires_attachment_after_days=payload.requires_attachment_after_days,
        comp_off_expiry_days=payload.comp_off_expiry_days,
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(lt)
    await session.flush()
    return _to_leave_type_resp(lt)


async def seed_india_leave_defaults(session: AsyncSession, ctx: TenantContext) -> list[LeaveTypeResponse]:
    existing_codes = set(
        (await session.execute(select(LeaveType.code).where(LeaveType.tenant_id == ctx.tenant_id))).scalars().all()
    )
    for item in INDIA_DEFAULT_LEAVE_TYPES:
        if str(item["code"]) in existing_codes:
            continue
        session.add(
            LeaveType(
                tenant_id=ctx.tenant_id,
                code=str(item["code"]),
                name=str(item["name"]),
                is_paid=bool(item["is_paid"]),
                annual_entitlement=item["annual_entitlement"],
                accrual_mode=str(item["accrual_mode"]),
                eligibility_jsonb=dict(item.get("eligibility_jsonb") or {}),
                sandwich_enabled=bool(item.get("sandwich_enabled", False)),
                carry_forward_cap=item.get("carry_forward_cap", Decimal("0.00")),
                encashable=bool(item.get("encashable", False)),
                requires_attachment_after_days=item.get("requires_attachment_after_days"),
                comp_off_expiry_days=item.get("comp_off_expiry_days"),
                created_by=ctx.identity_id,
                updated_by=ctx.identity_id,
            )
        )
    await session.flush()
    return await list_leave_types(session, ctx)


async def _get_actor_emp(session: AsyncSession, ctx: TenantContext) -> Employee:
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


async def get_employee_balances(
    session: AsyncSession, ctx: TenantContext, year: int
) -> list[LeaveBalanceResponse]:
    emp = await _get_actor_emp(session, ctx)
    types = (
        (
            await session.execute(
                select(LeaveType).where(LeaveType.tenant_id == ctx.tenant_id, LeaveType.deleted_at.is_(None))
            )
        )
        .scalars()
        .all()
    )
    bals = {
        b.leave_type_id: b
        for b in (
            await session.execute(
                select(LeaveBalance).where(
                    LeaveBalance.tenant_id == ctx.tenant_id,
                    LeaveBalance.employee_id == emp.id,
                    LeaveBalance.leave_year == year,
                )
            )
        )
        .scalars()
        .all()
    }
    res: list[LeaveBalanceResponse] = []
    for lt in types:
        b = bals.get(lt.id)
        if b is None:
            res.append(
                LeaveBalanceResponse(
                    leave_type_id=lt.id,
                    leave_code=lt.code,
                    leave_name=lt.name,
                    leave_year=year,
                    opening=Decimal("0.00"),
                    accrued=Decimal("0.00"),
                    used=Decimal("0.00"),
                    pending=Decimal("0.00"),
                    encashed=Decimal("0.00"),
                    lapsed=Decimal("0.00"),
                    available=Decimal("0.00"),
                )
            )
        else:
            res.append(
                LeaveBalanceResponse(
                    leave_type_id=lt.id,
                    leave_code=lt.code,
                    leave_name=lt.name,
                    leave_year=year,
                    opening=b.opening,
                    accrued=b.accrued,
                    used=b.used,
                    pending=b.pending,
                    encashed=b.encashed,
                    lapsed=b.lapsed,
                    available=compute_available_balance(b),
                )
            )
    return res


async def get_ledger_history(
    session: AsyncSession, ctx: TenantContext, leave_type_id: uuid.UUID, year: int
) -> list[LeaveLedgerEntryResponse]:
    emp = await _get_actor_emp(session, ctx)
    rows = (
        (
            await session.execute(
                select(LeaveLedger)
                .where(
                    LeaveLedger.tenant_id == ctx.tenant_id,
                    LeaveLedger.employee_id == emp.id,
                    LeaveLedger.leave_type_id == leave_type_id,
                    LeaveLedger.leave_year == year,
                )
                .order_by(LeaveLedger.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [
        LeaveLedgerEntryResponse(
            id=r.id,
            entry_type=r.entry_type,
            delta_days=r.delta_days,
            reason=r.reason,
            ref_id=r.ref_id,
            created_at=r.created_at,
        )
        for r in rows
    ]


async def _load_calendar_context(
    session: AsyncSession, tenant_id: uuid.UUID, emp: Employee, start_date: date, end_date: date
) -> tuple[set[date], dict[str, object]]:
    holidays = set(
        (
            await session.execute(
                select(HolidayCalendar.holiday_date).where(
                    HolidayCalendar.tenant_id == tenant_id,
                    HolidayCalendar.holiday_date >= start_date,
                    HolidayCalendar.holiday_date <= end_date,
                    HolidayCalendar.deleted_at.is_(None),
                    (HolidayCalendar.branch_id == emp.branch_id) | (HolidayCalendar.branch_id.is_(None)),
                )
            )
        )
        .scalars()
        .all()
    )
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
    eff = resolve_effective_policy(
        list(policies), employee_id=emp.id, dept_id=emp.dept_id, branch_id=emp.branch_id
    )
    weekly_off_cfg: dict[str, object] = eff.weekly_off_jsonb if eff else {"days": ["SUN"]}
    return holidays, weekly_off_cfg


async def preview_leave_request(
    session: AsyncSession, ctx: TenantContext, payload: LeavePreviewRequest
) -> LeavePreviewResponse:
    emp = await _get_actor_emp(session, ctx)
    lt = (
        await session.execute(
            select(LeaveType).where(
                LeaveType.id == payload.leave_type_id,
                LeaveType.tenant_id == ctx.tenant_id,
                LeaveType.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if lt is None:
        raise NotFoundError("Leave type not found.")

    holidays, weekly_off_cfg = await _load_calendar_context(
        session, ctx.tenant_id, emp, payload.start_date, payload.end_date
    )
    calc = calculate_leave_chargeable_days(
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_half_day=payload.is_half_day,
        sandwich_enabled=lt.sandwich_enabled,
        holidays=holidays,
        weekly_off_config=weekly_off_cfg,
        start_session=payload.start_session,
        end_session=payload.end_session,
    )

    bal = (
        await session.execute(
            select(LeaveBalance).where(
                LeaveBalance.tenant_id == ctx.tenant_id,
                LeaveBalance.employee_id == emp.id,
                LeaveBalance.leave_type_id == lt.id,
                LeaveBalance.leave_year == payload.start_date.year,
            )
        )
    ).scalar_one_or_none()
    avail = compute_available_balance(bal) if bal is not None else Decimal("0.00")
    att_req = bool(
        lt.requires_attachment_after_days is not None and calc.chargeable_days > lt.requires_attachment_after_days
    )
    sufficient = (not lt.is_paid) or (avail >= calc.chargeable_days)

    return LeavePreviewResponse(
        chargeable_days=calc.chargeable_days,
        sandwich_days=calc.sandwich_days,
        month_split=calc.month_split,
        attachment_required=att_req,
        available_balance=avail,
        sufficient_balance=sufficient,
    )


async def submit_leave_request(
    session: AsyncSession, ctx: TenantContext, payload: LeaveRequestCreate
) -> LeaveRequestResponse:
    contact = (payload.contact_number or "").strip()
    if contact and (len(contact) < 7 or any(ch not in "0123456789+- " for ch in contact)):
        raise ValidationError("Enter a contact number using digits, spaces, + or -.")

    emp = await _get_actor_emp(session, ctx)
    lt = (
        await session.execute(
            select(LeaveType).where(
                LeaveType.id == payload.leave_type_id,
                LeaveType.tenant_id == ctx.tenant_id,
                LeaveType.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if lt is None:
        raise NotFoundError("Leave type not found.")

    start_session, end_session, is_half = normalize_leave_sessions(
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_half_day=payload.is_half_day,
        start_session=payload.start_session,
        end_session=payload.end_session,
        require_session=payload.is_half_day,
    )
    overlapping_rows = (
        (
            await session.execute(
                select(LeaveRequest).where(
                    LeaveRequest.tenant_id == ctx.tenant_id,
                    LeaveRequest.employee_id == emp.id,
                    LeaveRequest.status.in_(["pending", "approved"]),
                    LeaveRequest.start_date <= payload.end_date,
                    LeaveRequest.end_date >= payload.start_date,
                    LeaveRequest.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    for existing in overlapping_rows:
        if leave_sessions_overlap(
            left_start=payload.start_date,
            left_end=payload.end_date,
            left_start_session=start_session,
            left_end_session=end_session,
            left_half=is_half,
            right_start=existing.start_date,
            right_end=existing.end_date,
            right_start_session=existing.start_session,
            right_end_session=existing.end_session,
            right_half=existing.is_half_day,
        ):
            raise ConflictError(
                "Overlapping leave request already exists for selected dates.",
                code="OVERLAPPING_LEAVE",
            )

    holidays, weekly_off_cfg = await _load_calendar_context(
        session, ctx.tenant_id, emp, payload.start_date, payload.end_date
    )
    calc = calculate_leave_chargeable_days(
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_half_day=is_half,
        sandwich_enabled=lt.sandwich_enabled,
        holidays=holidays,
        weekly_off_config=weekly_off_cfg,
        start_session=start_session,
        end_session=end_session,
    )

    tenure_days = max(0, (payload.start_date - emp.doj).days)
    validate_leave_eligibility(
        employee_status=emp.status,
        employee_gender=emp.gender,
        tenure_days=tenure_days,
        eligibility_rules=lt.eligibility_jsonb or {},
        requested_days=calc.chargeable_days,
        requires_attachment_after_days=lt.requires_attachment_after_days,
        has_attachment=bool(payload.attachment_s3_key),
    )

    month_split_str = {k: str(v) for k, v in calc.month_split.items()}
    req = LeaveRequest(
        tenant_id=ctx.tenant_id,
        employee_id=emp.id,
        leave_type_id=lt.id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_half_day=is_half,
        start_session=start_session,
        end_session=end_session,
        chargeable_days=calc.chargeable_days,
        sandwich_days=calc.sandwich_days,
        month_split_jsonb=month_split_str,
        attachment_s3_key=payload.attachment_s3_key,
        reason=payload.reason.strip(),
        address_during_leave=(payload.address_during_leave or "").strip() or None,
        contact_number=(payload.contact_number or "").strip() or None,
        status="pending",
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(req)
    await session.flush()

    await LeaveLedgerService.reserve_pending(
        session=session,
        tenant_id=ctx.tenant_id,
        employee_id=emp.id,
        leave_type_id=lt.id,
        leave_year=payload.start_date.year,
        days=calc.chargeable_days,
        is_paid=lt.is_paid,
        request_id=req.id,
        reason=f"Leave request {payload.start_date.isoformat()} to {payload.end_date.isoformat()}",
    )

    mgr_mid: uuid.UUID | None = None
    if emp.manager_id is not None:
        mgr_mid = (
            await session.execute(
                select(Employee.membership_id).where(
                    Employee.id == emp.manager_id, Employee.tenant_id == ctx.tenant_id
                )
            )
        ).scalar_one_or_none()

    await start_approval_instance(
        session=session,
        tenant_id=ctx.tenant_id,
        entity_type="leave_request",
        entity_id=req.id,
        requester_membership_id=ctx.membership_id,
        candidate_approvers=[mgr_mid],
    )

    return LeaveRequestResponse(
        id=req.id,
        employee_id=req.employee_id,
        leave_type_id=req.leave_type_id,
        start_date=req.start_date,
        end_date=req.end_date,
        is_half_day=req.is_half_day,
        start_session=req.start_session,
        end_session=req.end_session,
        chargeable_days=req.chargeable_days,
        sandwich_days=req.sandwich_days,
        month_split=month_split_str,
        status=req.status,
        reason=req.reason,
        address_during_leave=req.address_during_leave,
        contact_number=req.contact_number,
    )


async def list_my_leave_requests(session: AsyncSession, ctx: TenantContext) -> list[LeaveRequestResponse]:
    emp = await _get_actor_emp(session, ctx)
    rows = (
        (
            await session.execute(
                select(LeaveRequest)
                .where(
                    LeaveRequest.tenant_id == ctx.tenant_id,
                    LeaveRequest.employee_id == emp.id,
                    LeaveRequest.deleted_at.is_(None),
                )
                .order_by(LeaveRequest.start_date.desc())
            )
        )
        .scalars()
        .all()
    )
    return [
        LeaveRequestResponse(
            id=r.id,
            employee_id=r.employee_id,
            leave_type_id=r.leave_type_id,
            start_date=r.start_date,
            end_date=r.end_date,
            is_half_day=r.is_half_day,
            start_session=r.start_session,
            end_session=r.end_session,
            chargeable_days=r.chargeable_days,
            sandwich_days=r.sandwich_days,
            month_split=r.month_split_jsonb,
            status=r.status,
            reason=r.reason,
            address_during_leave=r.address_during_leave,
            contact_number=r.contact_number,
        )
        for r in rows
    ]


async def finalize_leave_decision(
    *,
    session: AsyncSession,
    ctx: TenantContext,
    request_id: uuid.UUID,
    approved: bool,
) -> None:
    req = (
        await session.execute(
            select(LeaveRequest).where(LeaveRequest.id == request_id, LeaveRequest.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if req is None:
        return

    req.status = "approved" if approved else "rejected"
    req.updated_by = ctx.identity_id
    if approved:
        from datetime import timedelta

        from src.employees.models import Employee
        from src.production.service import recompute_sheet_if_exists

        emp = (
            await session.execute(
                select(Employee).where(Employee.id == req.employee_id, Employee.tenant_id == ctx.tenant_id)
            )
        ).scalar_one_or_none()
        if emp is not None:
            cursor = req.start_date
            while cursor <= req.end_date:
                await recompute_sheet_if_exists(session, tenant_id=ctx.tenant_id, employee=emp, work_date=cursor)
                cursor += timedelta(days=1)
    await LeaveLedgerService.finalize_reserved(
        session=session,
        tenant_id=ctx.tenant_id,
        employee_id=req.employee_id,
        leave_type_id=req.leave_type_id,
        leave_year=req.start_date.year,
        days=req.chargeable_days,
        approved=approved,
        request_id=req.id,
    )


async def cancel_leave_request(
    *,
    session: AsyncSession,
    ctx: TenantContext,
    request_id: uuid.UUID,
) -> LeaveRequestResponse:
    req = (
        await session.execute(
            select(LeaveRequest).where(LeaveRequest.id == request_id, LeaveRequest.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if req is None:
        raise NotFoundError("Leave request not found.")
    if req.status in ("cancelled", "rejected"):
        raise ConflictError(f"Leave request is already {req.status}.")

    target_emp = (
        await session.execute(
            select(Employee).where(
                Employee.id == req.employee_id,
                Employee.tenant_id == ctx.tenant_id,
                Employee.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if target_emp is None:
        raise NotFoundError("Leave request not found.")
    actor_emp = (
        await session.execute(
            select(Employee).where(
                Employee.tenant_id == ctx.tenant_id,
                Employee.membership_id == ctx.membership_id,
                Employee.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    is_owner = actor_emp is not None and actor_emp.id == target_emp.id
    if not is_owner and not await actor_can_access_employee(session, ctx, target_emp, "leave.delete"):
        raise ForbiddenError("You do not have permission to cancel this leave request.")

    locked = (
        await session.execute(
            select(AttendanceDaily.id).where(
                AttendanceDaily.tenant_id == ctx.tenant_id,
                AttendanceDaily.employee_id == req.employee_id,
                AttendanceDaily.work_date >= req.start_date,
                AttendanceDaily.work_date <= req.end_date,
                AttendanceDaily.is_locked.is_(True),
            )
        )
    ).scalar_one_or_none()
    if locked is not None:
        raise ConflictError(
            "Cannot cancel leave after attendance is locked for payroll.",
            code="ATTENDANCE_LOCKED",
        )

    was_approved = req.status == "approved"
    req.status = "cancelled"
    req.updated_by = ctx.identity_id
    await cancel_approval_instance(
        session=session,
        tenant_id=ctx.tenant_id,
        entity_type="leave_request",
        entity_id=req.id,
    )
    await LeaveLedgerService.cancel_leave(
        session=session,
        tenant_id=ctx.tenant_id,
        employee_id=req.employee_id,
        leave_type_id=req.leave_type_id,
        leave_year=req.start_date.year,
        days=req.chargeable_days,
        was_approved=was_approved,
        request_id=req.id,
    )
    return LeaveRequestResponse(
        id=req.id,
        employee_id=req.employee_id,
        leave_type_id=req.leave_type_id,
        start_date=req.start_date,
        end_date=req.end_date,
        is_half_day=req.is_half_day,
        start_session=req.start_session,
        end_session=req.end_session,
        chargeable_days=req.chargeable_days,
        sandwich_days=req.sandwich_days,
        month_split=req.month_split_jsonb,
        status=req.status,
        reason=req.reason,
        address_during_leave=req.address_during_leave,
        contact_number=req.contact_number,
    )


async def adjust_leave_balance(
    *,
    session: AsyncSession,
    ctx: TenantContext,
    payload: LeaveAdjustmentRequest,
) -> LeaveBalanceResponse:
    lt = (
        await session.execute(
            select(LeaveType).where(LeaveType.id == payload.leave_type_id, LeaveType.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if lt is None:
        raise NotFoundError("Leave type not found.")

    emp = (
        await session.execute(
            select(Employee).where(
                Employee.id == payload.employee_id,
                Employee.tenant_id == ctx.tenant_id,
                Employee.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if emp is None:
        raise NotFoundError("Employee not found.")
    if not await actor_can_access_employee(session, ctx, emp, "leave.edit"):
        raise ForbiddenError(
            "You cannot adjust leave for this employee.",
            code="LEAVE_SCOPE_FORBIDDEN",
        )

    bal = await LeaveLedgerService.apply_hr_adjustment(
        session=session,
        tenant_id=ctx.tenant_id,
        employee_id=payload.employee_id,
        leave_type_id=payload.leave_type_id,
        leave_year=payload.leave_year,
        delta_days=payload.delta_days,
        reason=payload.reason.strip(),
        idempotency_key=f"hr_adj:{uuid.uuid4()}",
    )
    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="leave.hr_adjustment",
        entity_type="leave_balance",
        entity_id=bal.id,
        after_jsonb={"delta_days": str(payload.delta_days), "reason": payload.reason},
        support_grant_id=ctx.support_grant_id,
    )
    return LeaveBalanceResponse(
        leave_type_id=lt.id,
        leave_code=lt.code,
        leave_name=lt.name,
        leave_year=bal.leave_year,
        opening=bal.opening,
        accrued=bal.accrued,
        used=bal.used,
        pending=bal.pending,
        encashed=bal.encashed,
        lapsed=bal.lapsed,
        available=compute_available_balance(bal),
    )
