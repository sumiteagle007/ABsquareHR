"""Reporting-manager rules, employee picker, and organization chart."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from src.employees.models import Employee
from src.employees.schemas import EmployeePickerItem, OrgChartNode
from src.employees.validation import MANAGER_EDIT_ROLES, validate_no_reporting_cycle
from src.identity.dependencies import list_visible_employee_ids, load_actor_grants
from src.identity.models import Role, UserRoleAssignment
from src.org.models import Department, Designation

ACTIVE_EMPLOYEE_STATUSES = frozenset({"probation", "active", "notice"})


async def actor_can_edit_reporting_manager(session: AsyncSession, ctx: TenantContext) -> bool:
    grants = await load_actor_grants(session, ctx)
    return any(grant.role_code in MANAGER_EDIT_ROLES for grant in grants)


async def employee_role_codes(
    session: AsyncSession, *, tenant_id: uuid.UUID, membership_id: uuid.UUID | None
) -> list[str]:
    if membership_id is None:
        return []
    rows = (
        await session.execute(
            select(Role.code)
            .join(
                UserRoleAssignment,
                (UserRoleAssignment.role_id == Role.id)
                & (UserRoleAssignment.tenant_id == Role.tenant_id),
            )
            .where(
                UserRoleAssignment.tenant_id == tenant_id,
                UserRoleAssignment.membership_id == membership_id,
                UserRoleAssignment.deleted_at.is_(None),
                Role.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    return list(rows)


async def assert_reporting_manager(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    employee_id: uuid.UUID | None,
    manager_id: uuid.UUID | None,
    role_codes: list[str],
    required: bool,
) -> None:
    is_owner = "company_owner" in role_codes
    if manager_id is None:
        if required and not is_owner:
            raise ValidationError(
                "Reporting manager is required unless the employee is a Company Owner.",
                code="MANAGER_REQUIRED",
            )
        return
    if employee_id is not None and manager_id == employee_id:
        raise ConflictError("An employee cannot report to themselves.", code="REPORTING_CYCLE")

    manager = (
        await session.execute(
            select(Employee).where(
                Employee.tenant_id == tenant_id,
                Employee.id == manager_id,
                Employee.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if manager is None:
        raise NotFoundError("Reporting manager was not found.")
    if manager.status not in ACTIVE_EMPLOYEE_STATUSES:
        raise ValidationError(
            "Reporting manager is inactive. Choose an active employee.",
            code="MANAGER_INACTIVE",
        )
    if employee_id is None:
        return

    rows = (
        await session.execute(
            select(Employee.id, Employee.manager_id).where(
                Employee.tenant_id == tenant_id,
                Employee.deleted_at.is_(None),
            )
        )
    ).all()
    validate_no_reporting_cycle(employee_id, manager_id, {row[0]: row[1] for row in rows})


async def require_manager_edit_permission(session: AsyncSession, ctx: TenantContext) -> None:
    if not await actor_can_edit_reporting_manager(session, ctx):
        raise ForbiddenError(
            "Only HR, Admin, or Owner can change an employee's reporting manager.",
            code="MANAGER_EDIT_FORBIDDEN",
        )


async def list_employee_picker(
    session: AsyncSession,
    ctx: TenantContext,
    *,
    active_only: bool = True,
) -> list[EmployeePickerItem]:
    visible = await list_visible_employee_ids(session, ctx, "emp.view")
    if not visible:
        return []
    stmt = select(Employee).where(
        Employee.tenant_id == ctx.tenant_id,
        Employee.deleted_at.is_(None),
        Employee.id.in_(visible),
    )
    if active_only:
        stmt = stmt.where(Employee.status.in_(tuple(ACTIVE_EMPLOYEE_STATUSES)))
    rows = (await session.execute(stmt.order_by(Employee.emp_code))).scalars().all()
    return [
        EmployeePickerItem(
            id=row.id,
            emp_code=row.emp_code,
            first_name=row.first_name,
            last_name=row.last_name,
            status=row.status,
        )
        for row in rows
    ]


async def build_org_chart(session: AsyncSession, ctx: TenantContext) -> list[OrgChartNode]:
    employees = (
        await session.execute(
            select(Employee).where(
                Employee.tenant_id == ctx.tenant_id,
                Employee.deleted_at.is_(None),
                Employee.status != "exited",
            )
        )
    ).scalars().all()
    if not employees:
        return []

    dept_ids = {emp.dept_id for emp in employees}
    desig_ids = {emp.designation_id for emp in employees}
    departments = {
        row.id: row.name
        for row in (
            await session.execute(
                select(Department).where(
                    Department.tenant_id == ctx.tenant_id,
                    Department.id.in_(dept_ids),
                )
            )
        ).scalars().all()
    }
    designations = {
        row.id: row.name
        for row in (
            await session.execute(
                select(Designation).where(
                    Designation.tenant_id == ctx.tenant_id,
                    Designation.id.in_(desig_ids),
                )
            )
        ).scalars().all()
    }
    by_id = {emp.id: emp for emp in employees}
    children: dict[uuid.UUID | None, list[Employee]] = {}
    for emp in employees:
        parent = emp.manager_id if emp.manager_id in by_id else None
        children.setdefault(parent, []).append(emp)

    def role_label(emp: Employee) -> str:
        return designations.get(emp.designation_id, "Employee")

    def build(emp: Employee) -> OrgChartNode:
        manager = by_id.get(emp.manager_id) if emp.manager_id else None
        manager_inactive = bool(
            emp.manager_id and (manager is None or manager.status not in ACTIVE_EMPLOYEE_STATUSES)
        )
        kids = sorted(children.get(emp.id, []), key=lambda item: (item.first_name, item.last_name, item.emp_code))
        return OrgChartNode(
            id=emp.id,
            emp_code=emp.emp_code,
            name=f"{emp.first_name} {emp.last_name}".strip(),
            designation=designations.get(emp.designation_id, "—"),
            department=departments.get(emp.dept_id, "—"),
            role_label=role_label(emp),
            manager_id=emp.manager_id,
            manager_inactive=manager_inactive,
            children=[build(child) for child in kids],
        )

    roots = children.get(None, [])
    owners = [emp for emp in roots if emp.manager_id is None]
    others = [emp for emp in roots if emp.manager_id is not None]
    ordered = sorted(owners, key=lambda item: item.emp_code) + sorted(others, key=lambda item: item.emp_code)
    return [build(emp) for emp in ordered]
