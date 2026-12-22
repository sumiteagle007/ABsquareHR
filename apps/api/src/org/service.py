"""Organization service layer with cycle prevention, multi-entity gating & delete guards."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from src.identity.service import write_audit_log
from src.org.models import (
    Branch,
    CostCenter,
    Department,
    Designation,
    EmployeeIdSeries,
    Grade,
    LegalEntity,
    PayGroup,
)
from src.org.schemas import (
    BranchCreateRequest,
    BranchLocationUpdateRequest,
    BranchResponse,
    CostCenterCreateRequest,
    CostCenterResponse,
    DepartmentCreateRequest,
    DepartmentResponse,
    DesignationCreateRequest,
    DesignationResponse,
    GradeCreateRequest,
    GradeResponse,
    IdSeriesCreateRequest,
    IdSeriesResponse,
    LegalEntityCreateRequest,
    LegalEntityResponse,
    OrgSettingsToggles,
    OrgSettingsUpdateRequest,
    PayGroupCreateRequest,
    PayGroupResponse,
)
from src.platform.models import Tenant


def validate_department_no_cycle(
    dept_id: uuid.UUID | None,
    proposed_parent_id: uuid.UUID | None,
    parent_map: dict[uuid.UUID, uuid.UUID | None],
) -> None:
    """Reject self-parenting or circular parent department hierarchies."""
    if proposed_parent_id is None:
        return
    if dept_id is not None and proposed_parent_id == dept_id:
        raise ConflictError("A department cannot be its own parent.", code="DEPT_CYCLE")
    visited: set[uuid.UUID] = set()
    cursor: uuid.UUID | None = proposed_parent_id
    while cursor is not None:
        if dept_id is not None and cursor == dept_id:
            raise ConflictError("Circular department hierarchy detected.", code="DEPT_CYCLE")
        if cursor in visited:
            raise ConflictError("Circular department hierarchy detected.", code="DEPT_CYCLE")
        visited.add(cursor)
        cursor = parent_map.get(cursor)


async def _resolve_entity_id(
    session: AsyncSession, tenant_id: uuid.UUID, explicit_id: uuid.UUID | None
) -> uuid.UUID:
    if explicit_id is not None:
        entity = (
            await session.execute(
                select(LegalEntity).where(
                    LegalEntity.id == explicit_id,
                    LegalEntity.tenant_id == tenant_id,
                    LegalEntity.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if entity is None:
            raise NotFoundError("Legal entity not found.")
        return entity.id

    default_entity = (
        await session.execute(
            select(LegalEntity).where(
                LegalEntity.tenant_id == tenant_id,
                LegalEntity.is_default.is_(True),
                LegalEntity.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if default_entity is None:
        raise NotFoundError("Default legal entity not found.")
    return default_entity.id


async def list_legal_entities(session: AsyncSession, ctx: TenantContext) -> list[LegalEntityResponse]:
    rows = (
        await session.execute(
            select(LegalEntity)
            .where(LegalEntity.tenant_id == ctx.tenant_id, LegalEntity.deleted_at.is_(None))
            .order_by(LegalEntity.is_default.desc(), LegalEntity.name)
        )
    ).scalars().all()
    return [
        LegalEntityResponse(
            id=r.id,
            tenant_id=r.tenant_id,
            name=r.name,
            is_default=r.is_default,
            pan=r.pan,
            tan=r.tan,
            pf_est_code=r.pf_est_code,
            esi_code=r.esi_code,
        )
        for r in rows
    ]


async def create_legal_entity(
    session: AsyncSession, ctx: TenantContext, payload: LegalEntityCreateRequest
) -> LegalEntityResponse:
    tenant = (await session.execute(select(Tenant).where(Tenant.id == ctx.tenant_id))).scalar_one()
    existing_count = (
        await session.execute(
            select(func.count(LegalEntity.id)).where(
                LegalEntity.tenant_id == ctx.tenant_id,
                LegalEntity.deleted_at.is_(None),
            )
        )
    ).scalar_one()
    if existing_count >= 1 and not tenant.multi_entity_enabled:
        raise ForbiddenError(
            "Multiple legal entities require Growth/Scale plan with Multi-Entity enabled.",
            code="MULTI_ENTITY_DISABLED",
        )
    entity = LegalEntity(
        tenant_id=ctx.tenant_id,
        name=payload.name.strip(),
        is_default=existing_count == 0,
        pan=payload.pan,
        tan=payload.tan,
        pf_est_code=payload.pf_est_code,
        esi_code=payload.esi_code,
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(entity)
    await session.flush()
    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="org.legal_entity.created",
        entity_type="legal_entity",
        entity_id=entity.id,
        after_jsonb={"name": entity.name},
        support_grant_id=ctx.support_grant_id,
    )
    return LegalEntityResponse(
        id=entity.id,
        tenant_id=entity.tenant_id,
        name=entity.name,
        is_default=entity.is_default,
        pan=entity.pan,
        tan=entity.tan,
        pf_est_code=entity.pf_est_code,
        esi_code=entity.esi_code,
    )


async def list_branches(session: AsyncSession, ctx: TenantContext) -> list[BranchResponse]:
    rows = (
        await session.execute(
            select(Branch)
            .where(Branch.tenant_id == ctx.tenant_id, Branch.deleted_at.is_(None))
            .order_by(Branch.name)
        )
    ).scalars().all()
    return [
        BranchResponse(
            id=b.id,
            legal_entity_id=b.legal_entity_id,
            name=b.name,
            state_code=b.state_code,
            country_code=b.country_code,
            timezone=b.timezone,
            lat=b.lat,
            lng=b.lng,
            geofence_radius_m=b.geofence_radius_m,
            allowed_ips=list(b.allowed_ips_jsonb or []),
        )
        for b in rows
    ]


async def create_branch(
    session: AsyncSession, ctx: TenantContext, payload: BranchCreateRequest
) -> BranchResponse:
    entity_id = await _resolve_entity_id(session, ctx.tenant_id, payload.legal_entity_id)
    branch = Branch(
        tenant_id=ctx.tenant_id,
        legal_entity_id=entity_id,
        name=payload.name.strip(),
        state_code=payload.state_code.strip().upper(),
        country_code=payload.country_code.strip().upper(),
        timezone=payload.timezone.strip(),
        lat=payload.lat,
        lng=payload.lng,
        geofence_radius_m=payload.geofence_radius_m,
        allowed_ips_jsonb=payload.allowed_ips,
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(branch)
    await session.flush()
    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="org.branch.created",
        entity_type="branch",
        entity_id=branch.id,
        after_jsonb={"name": branch.name, "state_code": branch.state_code},
        support_grant_id=ctx.support_grant_id,
    )
    return BranchResponse(
        id=branch.id,
        legal_entity_id=branch.legal_entity_id,
        name=branch.name,
        state_code=branch.state_code,
        country_code=branch.country_code,
        timezone=branch.timezone,
        lat=branch.lat,
        lng=branch.lng,
        geofence_radius_m=branch.geofence_radius_m,
        allowed_ips=list(branch.allowed_ips_jsonb or []),
    )


async def update_branch_location(
    session: AsyncSession,
    ctx: TenantContext,
    branch_id: uuid.UUID,
    payload: BranchLocationUpdateRequest,
) -> BranchResponse:
    branch = (
        await session.execute(
            select(Branch).where(
                Branch.id == branch_id, Branch.tenant_id == ctx.tenant_id, Branch.deleted_at.is_(None)
            )
        )
    ).scalar_one_or_none()
    if branch is None:
        raise NotFoundError("Branch not found.")

    before: dict[str, object] = {
        "lat": str(branch.lat) if branch.lat is not None else None,
        "lng": str(branch.lng) if branch.lng is not None else None,
        "geofence_radius_m": branch.geofence_radius_m,
    }
    branch.lat = payload.lat
    branch.lng = payload.lng
    branch.geofence_radius_m = payload.geofence_radius_m
    branch.updated_by = ctx.identity_id
    await session.flush()
    after: dict[str, object] = {
        "lat": str(branch.lat),
        "lng": str(branch.lng),
        "geofence_radius_m": branch.geofence_radius_m,
    }
    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="org.branch.location_updated",
        entity_type="branch",
        entity_id=branch.id,
        before_jsonb=before,
        after_jsonb=after,
        support_grant_id=ctx.support_grant_id,
    )
    return BranchResponse(
        id=branch.id,
        legal_entity_id=branch.legal_entity_id,
        name=branch.name,
        state_code=branch.state_code,
        country_code=branch.country_code,
        timezone=branch.timezone,
        lat=branch.lat,
        lng=branch.lng,
        geofence_radius_m=branch.geofence_radius_m,
        allowed_ips=list(branch.allowed_ips_jsonb or []),
    )


async def delete_branch(session: AsyncSession, ctx: TenantContext, branch_id: uuid.UUID) -> None:
    from src.employees.models import Employee

    branch = (
        await session.execute(
            select(Branch).where(
                Branch.id == branch_id, Branch.tenant_id == ctx.tenant_id, Branch.deleted_at.is_(None)
            )
        )
    ).scalar_one_or_none()
    if branch is None:
        raise NotFoundError("Branch not found.")

    active_emp_count = (
        await session.execute(
            select(func.count(Employee.id)).where(
                Employee.tenant_id == ctx.tenant_id,
                Employee.branch_id == branch_id,
                Employee.deleted_at.is_(None),
            )
        )
    ).scalar_one()
    if active_emp_count > 0:
        raise ConflictError(
            "Cannot delete branch with assigned employees. Reassign employees first.",
            code="BRANCH_IN_USE",
        )
    branch.deleted_at = datetime.now(UTC)
    branch.updated_by = ctx.identity_id


async def list_departments(session: AsyncSession, ctx: TenantContext) -> list[DepartmentResponse]:
    rows = (
        await session.execute(
            select(Department)
            .where(Department.tenant_id == ctx.tenant_id, Department.deleted_at.is_(None))
            .order_by(Department.name)
        )
    ).scalars().all()
    return [
        DepartmentResponse(
            id=d.id,
            legal_entity_id=d.legal_entity_id,
            parent_dept_id=d.parent_dept_id,
            name=d.name,
            code=d.code,
            head_employee_id=d.head_employee_id,
        )
        for d in rows
    ]


async def create_department(
    session: AsyncSession, ctx: TenantContext, payload: DepartmentCreateRequest
) -> DepartmentResponse:
    entity_id = await _resolve_entity_id(session, ctx.tenant_id, payload.legal_entity_id)
    code_norm = payload.code.strip().upper()
    dup_dept = (
        await session.execute(
            select(Department.id)
            .where(
                Department.tenant_id == ctx.tenant_id,
                Department.legal_entity_id == entity_id,
                func.upper(Department.code) == code_norm,
                Department.deleted_at.is_(None),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if dup_dept is not None:
        raise ConflictError(
            f"Department code '{code_norm}' already exists.",
            code="DUPLICATE_DEPT_CODE",
        )
    if payload.parent_dept_id is not None:
        all_depts = (
            await session.execute(
                select(Department).where(
                    Department.tenant_id == ctx.tenant_id, Department.deleted_at.is_(None)
                )
            )
        ).scalars().all()
        parent_map = {d.id: d.parent_dept_id for d in all_depts}
        if payload.parent_dept_id not in parent_map:
            raise NotFoundError("Parent department not found.")
        validate_department_no_cycle(None, payload.parent_dept_id, parent_map)

    dept = Department(
        tenant_id=ctx.tenant_id,
        legal_entity_id=entity_id,
        parent_dept_id=payload.parent_dept_id,
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(dept)
    await session.flush()
    return DepartmentResponse(
        id=dept.id,
        legal_entity_id=dept.legal_entity_id,
        parent_dept_id=dept.parent_dept_id,
        name=dept.name,
        code=dept.code,
        head_employee_id=dept.head_employee_id,
    )


async def delete_department(session: AsyncSession, ctx: TenantContext, dept_id: uuid.UUID) -> None:
    from src.employees.models import Employee

    dept = (
        await session.execute(
            select(Department).where(
                Department.id == dept_id, Department.tenant_id == ctx.tenant_id, Department.deleted_at.is_(None)
            )
        )
    ).scalar_one_or_none()
    if dept is None:
        raise NotFoundError("Department not found.")

    active_emp_count = (
        await session.execute(
            select(func.count(Employee.id)).where(
                Employee.tenant_id == ctx.tenant_id,
                Employee.dept_id == dept_id,
                Employee.deleted_at.is_(None),
            )
        )
    ).scalar_one()
    if active_emp_count > 0:
        raise ConflictError(
            "Cannot delete department with assigned employees. Reassign employees first.",
            code="DEPT_IN_USE",
        )
    child_count = (
        await session.execute(
            select(func.count(Department.id)).where(
                Department.tenant_id == ctx.tenant_id,
                Department.parent_dept_id == dept_id,
                Department.deleted_at.is_(None),
            )
        )
    ).scalar_one()
    if child_count > 0:
        raise ConflictError(
            "Cannot delete a department that still has child departments.",
            code="DEPT_HAS_CHILDREN",
        )
    dept.deleted_at = datetime.now(UTC)
    dept.updated_by = ctx.identity_id


async def list_designations(session: AsyncSession, ctx: TenantContext) -> list[DesignationResponse]:
    rows = (
        await session.execute(
            select(Designation)
            .where(Designation.tenant_id == ctx.tenant_id, Designation.deleted_at.is_(None))
            .order_by(Designation.name)
        )
    ).scalars().all()
    return [DesignationResponse(id=r.id, name=r.name, code=r.code, grade_id=r.grade_id) for r in rows]


async def create_designation(
    session: AsyncSession, ctx: TenantContext, payload: DesignationCreateRequest
) -> DesignationResponse:
    code_norm = payload.code.strip().upper()
    dup_desig = (
        await session.execute(
            select(Designation.id)
            .where(
                Designation.tenant_id == ctx.tenant_id,
                func.upper(Designation.code) == code_norm,
                Designation.deleted_at.is_(None),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if dup_desig is not None:
        raise ConflictError(
            f"Designation code '{code_norm}' already exists.",
            code="DUPLICATE_DESIGNATION_CODE",
        )
    desig = Designation(
        tenant_id=ctx.tenant_id,
        name=payload.name.strip(),
        code=code_norm,
        grade_id=payload.grade_id,
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(desig)
    await session.flush()
    return DesignationResponse(id=desig.id, name=desig.name, code=desig.code, grade_id=desig.grade_id)


async def delete_designation(
    session: AsyncSession, ctx: TenantContext, designation_id: uuid.UUID
) -> None:
    from src.employees.models import Employee

    desig = (
        await session.execute(
            select(Designation).where(
                Designation.id == designation_id,
                Designation.tenant_id == ctx.tenant_id,
                Designation.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if desig is None:
        raise NotFoundError("Designation not found.")

    active_emp_count = (
        await session.execute(
            select(func.count(Employee.id)).where(
                Employee.tenant_id == ctx.tenant_id,
                Employee.designation_id == designation_id,
                Employee.deleted_at.is_(None),
            )
        )
    ).scalar_one()
    if active_emp_count > 0:
        raise ConflictError(
            "Cannot delete designation with assigned employees. Reassign employees first.",
            code="DESIGNATION_IN_USE",
        )
    desig.deleted_at = datetime.now(UTC)
    desig.updated_by = ctx.identity_id


async def list_grades(session: AsyncSession, ctx: TenantContext) -> list[GradeResponse]:
    rows = (
        await session.execute(
            select(Grade)
            .where(Grade.tenant_id == ctx.tenant_id, Grade.deleted_at.is_(None))
            .order_by(Grade.level_order, Grade.name)
        )
    ).scalars().all()
    return [
        GradeResponse(
            id=g.id, legal_entity_id=g.legal_entity_id, name=g.name, code=g.code, level_order=g.level_order
        )
        for g in rows
    ]


async def create_grade(
    session: AsyncSession, ctx: TenantContext, payload: GradeCreateRequest
) -> GradeResponse:
    entity_id = await _resolve_entity_id(session, ctx.tenant_id, payload.legal_entity_id)
    grade = Grade(
        tenant_id=ctx.tenant_id,
        legal_entity_id=entity_id,
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        level_order=payload.level_order,
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(grade)
    await session.flush()
    return GradeResponse(
        id=grade.id,
        legal_entity_id=grade.legal_entity_id,
        name=grade.name,
        code=grade.code,
        level_order=grade.level_order,
    )


async def list_cost_centers(session: AsyncSession, ctx: TenantContext) -> list[CostCenterResponse]:
    rows = (
        await session.execute(
            select(CostCenter)
            .where(CostCenter.tenant_id == ctx.tenant_id, CostCenter.deleted_at.is_(None))
            .order_by(CostCenter.name)
        )
    ).scalars().all()
    return [
        CostCenterResponse(id=c.id, legal_entity_id=c.legal_entity_id, name=c.name, code=c.code)
        for c in rows
    ]


async def create_cost_center(
    session: AsyncSession, ctx: TenantContext, payload: CostCenterCreateRequest
) -> CostCenterResponse:
    entity_id = await _resolve_entity_id(session, ctx.tenant_id, payload.legal_entity_id)
    cc = CostCenter(
        tenant_id=ctx.tenant_id,
        legal_entity_id=entity_id,
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(cc)
    await session.flush()
    return CostCenterResponse(id=cc.id, legal_entity_id=cc.legal_entity_id, name=cc.name, code=cc.code)


async def list_pay_groups(session: AsyncSession, ctx: TenantContext) -> list[PayGroupResponse]:
    rows = (
        await session.execute(
            select(PayGroup)
            .where(PayGroup.tenant_id == ctx.tenant_id, PayGroup.deleted_at.is_(None))
            .order_by(PayGroup.name)
        )
    ).scalars().all()
    return [
        PayGroupResponse(
            id=p.id,
            legal_entity_id=p.legal_entity_id,
            name=p.name,
            pay_day_of_month=p.pay_day_of_month,
            attendance_cutoff_start_day=p.attendance_cutoff_start_day,
            attendance_cutoff_end_day=p.attendance_cutoff_end_day,
            day_calc_basis=p.day_calc_basis,
        )
        for p in rows
    ]


async def create_pay_group(
    session: AsyncSession, ctx: TenantContext, payload: PayGroupCreateRequest
) -> PayGroupResponse:
    entity_id = await _resolve_entity_id(session, ctx.tenant_id, payload.legal_entity_id)
    pg = PayGroup(
        tenant_id=ctx.tenant_id,
        legal_entity_id=entity_id,
        name=payload.name.strip(),
        pay_day_of_month=payload.pay_day_of_month,
        attendance_cutoff_start_day=payload.attendance_cutoff_start_day,
        attendance_cutoff_end_day=payload.attendance_cutoff_end_day,
        day_calc_basis=payload.day_calc_basis,
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(pg)
    await session.flush()
    return PayGroupResponse(
        id=pg.id,
        legal_entity_id=pg.legal_entity_id,
        name=pg.name,
        pay_day_of_month=pg.pay_day_of_month,
        attendance_cutoff_start_day=pg.attendance_cutoff_start_day,
        attendance_cutoff_end_day=pg.attendance_cutoff_end_day,
        day_calc_basis=pg.day_calc_basis,
    )


async def delete_pay_group(session: AsyncSession, ctx: TenantContext, pay_group_id: uuid.UUID) -> None:
    from src.employees.models import Employee
    from src.payroll.models import PayrollRun

    pay_group = (
        await session.execute(
            select(PayGroup).where(
                PayGroup.id == pay_group_id,
                PayGroup.tenant_id == ctx.tenant_id,
                PayGroup.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if pay_group is None:
        raise NotFoundError("Pay group not found.")

    active_emp_count = (
        await session.execute(
            select(func.count(Employee.id)).where(
                Employee.tenant_id == ctx.tenant_id,
                Employee.pay_group_id == pay_group_id,
                Employee.deleted_at.is_(None),
            )
        )
    ).scalar_one()
    if active_emp_count > 0:
        raise ConflictError(
            "Cannot delete pay group with assigned employees. Reassign employees first.",
            code="PAY_GROUP_IN_USE",
        )
    payroll_count = (
        await session.execute(
            select(func.count(PayrollRun.id)).where(
                PayrollRun.tenant_id == ctx.tenant_id,
                PayrollRun.pay_group_id == pay_group_id,
                PayrollRun.deleted_at.is_(None),
            )
        )
    ).scalar_one()
    if payroll_count > 0:
        raise ConflictError(
            "Cannot delete a pay group that already has payroll runs.",
            code="PAY_GROUP_IN_USE",
        )
    pay_group.deleted_at = datetime.now(UTC)
    pay_group.updated_by = ctx.identity_id


async def list_id_series(session: AsyncSession, ctx: TenantContext) -> list[IdSeriesResponse]:
    rows = (
        await session.execute(
            select(EmployeeIdSeries)
            .where(EmployeeIdSeries.tenant_id == ctx.tenant_id, EmployeeIdSeries.deleted_at.is_(None))
            .order_by(EmployeeIdSeries.employment_type)
        )
    ).scalars().all()
    return [
        IdSeriesResponse(
            id=s.id,
            legal_entity_id=s.legal_entity_id,
            employment_type=s.employment_type,
            prefix=s.prefix,
            next_number=s.next_number,
            padding_width=s.padding_width,
        )
        for s in rows
    ]


async def create_id_series(
    session: AsyncSession, ctx: TenantContext, payload: IdSeriesCreateRequest
) -> IdSeriesResponse:
    entity_id = await _resolve_entity_id(session, ctx.tenant_id, payload.legal_entity_id)
    series = EmployeeIdSeries(
        tenant_id=ctx.tenant_id,
        legal_entity_id=entity_id,
        employment_type=payload.employment_type,
        prefix=payload.prefix.strip(),
        next_number=payload.next_number,
        padding_width=payload.padding_width,
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(series)
    await session.flush()
    return IdSeriesResponse(
        id=series.id,
        legal_entity_id=series.legal_entity_id,
        employment_type=series.employment_type,
        prefix=series.prefix,
        next_number=series.next_number,
        padding_width=series.padding_width,
    )


async def get_org_settings(session: AsyncSession, ctx: TenantContext) -> OrgSettingsToggles:
    tenant = (await session.execute(select(Tenant).where(Tenant.id == ctx.tenant_id))).scalar_one()
    org_cfg = dict((tenant.settings_jsonb or {}).get("org_toggles", {}))
    return OrgSettingsToggles(
        multi_entity_enabled=tenant.multi_entity_enabled,
        enable_grades=bool(org_cfg.get("enable_grades", False)),
        enable_cost_centers=bool(org_cfg.get("enable_cost_centers", False)),
        enable_dotted_manager=bool(org_cfg.get("enable_dotted_manager", False)),
        enable_employee_categories=bool(org_cfg.get("enable_employee_categories", False)),
    )


async def update_org_settings(
    session: AsyncSession, ctx: TenantContext, payload: OrgSettingsUpdateRequest
) -> OrgSettingsToggles:
    tenant = (await session.execute(select(Tenant).where(Tenant.id == ctx.tenant_id))).scalar_one()
    settings_copy = dict(tenant.settings_jsonb or {})
    toggles = dict(settings_copy.get("org_toggles", {}))
    for key in ("enable_grades", "enable_cost_centers", "enable_dotted_manager", "enable_employee_categories"):
        val = getattr(payload, key)
        if val is not None:
            toggles[key] = val
    settings_copy["org_toggles"] = toggles
    tenant.settings_jsonb = settings_copy
    tenant.updated_at = datetime.now(UTC)
    return await get_org_settings(session, ctx)
