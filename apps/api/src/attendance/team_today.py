"""Today's direct-report attendance for managers."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.attendance.models import AttendanceDaily
from src.attendance.schemas import TeamAttendanceTodayMember, TeamAttendanceTodayResponse
from src.attendance.service import _get_actor_employee, resolve_active_duty
from src.core.database import TenantContext
from src.employees.models import Employee
from src.leave.models import LeaveRequest
from src.org.models import Branch

PRESENT_STATUSES = frozenset({"present", "half_day", "late"})


async def team_attendance_today(session: AsyncSession, ctx: TenantContext) -> TeamAttendanceTodayResponse:
    actor = await _get_actor_employee(session, ctx)
    branch = (
        await session.execute(
            select(Branch).where(Branch.id == actor.branch_id, Branch.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    tz = ZoneInfo((branch.timezone if branch else None) or "Asia/Kolkata")
    work_date = datetime.now(tz).date()

    reports = (
        await session.execute(
            select(Employee)
            .where(
                Employee.tenant_id == ctx.tenant_id,
                Employee.manager_id == actor.id,
                Employee.deleted_at.is_(None),
                Employee.status != "exited",
            )
            .order_by(Employee.first_name, Employee.last_name)
        )
    ).scalars().all()
    if not reports:
        return TeamAttendanceTodayResponse(
            work_date=work_date,
            present_count=0,
            total_direct_reports=0,
            members=[],
        )

    report_ids = [emp.id for emp in reports]
    branch_ids = {emp.branch_id for emp in reports}
    branches = {
        row.id: row
        for row in (
            await session.execute(
                select(Branch).where(Branch.tenant_id == ctx.tenant_id, Branch.id.in_(branch_ids))
            )
        ).scalars().all()
    }
    duty_dates: dict = {}
    for emp in reports:
        emp_branch = branches.get(emp.branch_id) or branch
        if emp_branch is None:
            duty_dates[emp.id] = work_date
            continue
        duty_date, _shift, _emp_tz = await resolve_active_duty(
            session, tenant_id=ctx.tenant_id, employee=emp, branch=emp_branch
        )
        duty_dates[emp.id] = duty_date

    min_date = min(duty_dates.values())
    max_date = max(duty_dates.values())
    daily_rows = (
        await session.execute(
            select(AttendanceDaily).where(
                AttendanceDaily.tenant_id == ctx.tenant_id,
                AttendanceDaily.employee_id.in_(report_ids),
                AttendanceDaily.work_date >= min_date,
                AttendanceDaily.work_date <= max_date,
                AttendanceDaily.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    daily_by_emp_date = {(row.employee_id, row.work_date): row for row in daily_rows}

    leave_rows = (
        await session.execute(
            select(LeaveRequest.employee_id, LeaveRequest.start_date, LeaveRequest.end_date).where(
                LeaveRequest.tenant_id == ctx.tenant_id,
                LeaveRequest.employee_id.in_(report_ids),
                LeaveRequest.start_date <= max_date,
                LeaveRequest.end_date >= min_date,
                LeaveRequest.status == "approved",
                LeaveRequest.deleted_at.is_(None),
            )
        )
    ).all()

    members: list[TeamAttendanceTodayMember] = []
    present_count = 0
    for emp in reports:
        duty_date = duty_dates[emp.id]
        on_leave = any(
            employee_id == emp.id and start_date <= duty_date <= end_date
            for employee_id, start_date, end_date in leave_rows
        )
        daily = daily_by_emp_date.get((emp.id, duty_date))
        if on_leave:
            status = "on_leave"
        elif daily is not None and daily.status in PRESENT_STATUSES:
            status = "present"
            present_count += 1
        else:
            status = "absent"
        members.append(
            TeamAttendanceTodayMember(
                employee_id=emp.id,
                employee_name=f"{emp.first_name} {emp.last_name}".strip(),
                emp_code=emp.emp_code,
                status=status,
            )
        )
    return TeamAttendanceTodayResponse(
        work_date=work_date,
        present_count=present_count,
        total_direct_reports=len(reports),
        members=members,
    )
