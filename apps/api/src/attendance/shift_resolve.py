"""Resolve the shift for one employee on one work date: roster, assignment, policy."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.attendance.engine import resolve_effective_policy
from src.attendance.models import AttendancePolicy, EmployeeShiftAssignment, Shift
from src.employees.models import Employee
from src.onboarding.models import ShiftRoster


async def resolve_shift_for_date(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    employee: Employee,
    work_date: date,
) -> tuple[Shift | None, bool]:
    """Return (shift, weekly_off_override). Shift is None when unassigned."""
    roster = (
        await session.execute(
            select(ShiftRoster)
            .where(
                ShiftRoster.tenant_id == tenant_id,
                ShiftRoster.employee_id == employee.id,
                ShiftRoster.roster_date == work_date,
                ShiftRoster.deleted_at.is_(None),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    weekly_off = bool(roster.is_weekly_off) if roster is not None else False
    if roster is not None:
        shift = (
            await session.execute(
                select(Shift).where(
                    Shift.id == roster.shift_id,
                    Shift.tenant_id == tenant_id,
                    Shift.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if shift is not None:
            return shift, weekly_off

    assignment = (
        await session.execute(
            select(EmployeeShiftAssignment)
            .where(
                EmployeeShiftAssignment.tenant_id == tenant_id,
                EmployeeShiftAssignment.employee_id == employee.id,
                EmployeeShiftAssignment.deleted_at.is_(None),
                EmployeeShiftAssignment.effective_from <= work_date,
                or_(
                    EmployeeShiftAssignment.effective_to.is_(None),
                    EmployeeShiftAssignment.effective_to >= work_date,
                ),
            )
            .order_by(EmployeeShiftAssignment.effective_from.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if assignment is not None:
        shift = (
            await session.execute(
                select(Shift).where(
                    Shift.id == assignment.shift_id,
                    Shift.tenant_id == tenant_id,
                    Shift.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if shift is not None:
            return shift, weekly_off

    policies = (
        await session.execute(
            select(AttendancePolicy).where(
                AttendancePolicy.tenant_id == tenant_id,
                AttendancePolicy.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    policy = resolve_effective_policy(
        list(policies),
        employee_id=employee.id,
        dept_id=employee.dept_id,
        branch_id=employee.branch_id,
    )
    if policy and policy.shift_id:
        shift = (
            await session.execute(
                select(Shift).where(
                    Shift.id == policy.shift_id,
                    Shift.tenant_id == tenant_id,
                    Shift.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if shift is not None:
            return shift, weekly_off
    return None, weekly_off
