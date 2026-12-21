"""No-Code Builders Service: Custom Roles (No-Escalation), Workflows + Dry-Run & Custom Fields."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.builders.engine import simulate_conditional_workflow
from src.builders.schemas import (
    CustomFieldCreateRequest,
    CustomFieldResponse,
    CustomRoleCreateRequest,
    RoleSummaryResponse,
    WorkflowConfigResponse,
    WorkflowConfigUpsertRequest,
    WorkflowSimulateRequest,
    WorkflowSimulateResponse,
    WorkflowSimulateStepResponse,
)
from src.core.database import TenantContext
from src.core.exceptions import ConflictError, NotFoundError, ValidationError
from src.identity.dependencies import load_actor_grants
from src.identity.models import Role
from src.identity.rbac import assert_no_privilege_escalation
from src.identity.service import write_audit_log
from src.onboarding.models import CustomFieldDefinition
from src.workflows.models import ApprovalWorkflow


async def list_roles(session: AsyncSession, ctx: TenantContext) -> list[RoleSummaryResponse]:
    rows = (
        await session.execute(
            select(Role)
            .where(Role.tenant_id == ctx.tenant_id, Role.deleted_at.is_(None))
            .order_by(Role.is_system_template.desc(), Role.name.asc())
        )
    ).scalars().all()
    return [
        RoleSummaryResponse(
            id=r.id,
            code=r.code,
            name=r.name,
            is_system_template=r.is_system_template,
            requires_mfa=r.requires_mfa,
            permissions=list(r.permissions_jsonb or []),
            sensitive_flags=list(r.sensitive_flags_jsonb or []),
        )
        for r in rows
    ]


async def create_custom_role(
    session: AsyncSession, ctx: TenantContext, payload: CustomRoleCreateRequest
) -> RoleSummaryResponse:
    grants = await load_actor_grants(session, ctx)
    actor_roles = {g.role_code for g in grants}
    actor_perms = {p for g in grants for p in g.permissions}
    actor_flags = {f for g in grants for f in g.sensitive_flags}

    # Strictly enforce No-Privilege-Escalation Rule (D-024 / ST-203)
    assert_no_privilege_escalation(
        actor_role_codes=actor_roles,
        actor_permissions=actor_perms | actor_flags,
        target_permissions=set(payload.permissions) | set(payload.sensitive_flags),
    )

    code = payload.code.strip().lower().replace(" ", "_")
    existing = (
        await session.execute(
            select(Role).where(Role.tenant_id == ctx.tenant_id, Role.code == code)
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(f"Role code '{code}' already exists.", code="ROLE_CODE_EXISTS")

    role = Role(
        tenant_id=ctx.tenant_id,
        code=code,
        name=payload.name.strip(),
        is_system_template=False,
        requires_mfa=payload.requires_mfa,
        permissions_jsonb=sorted(set(payload.permissions)),
        sensitive_flags_jsonb=sorted(set(payload.sensitive_flags)),
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(role)
    await session.flush()
    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="builders.role.created",
        entity_type="role",
        entity_id=role.id,
        after_jsonb={"code": role.code, "permissions": role.permissions_jsonb},
    )
    return RoleSummaryResponse(
        id=role.id,
        code=role.code,
        name=role.name,
        is_system_template=role.is_system_template,
        requires_mfa=role.requires_mfa,
        permissions=list(role.permissions_jsonb),
        sensitive_flags=list(role.sensitive_flags_jsonb),
    )


async def list_workflows(
    session: AsyncSession, ctx: TenantContext
) -> list[WorkflowConfigResponse]:
    rows = (
        await session.execute(
            select(ApprovalWorkflow)
            .where(ApprovalWorkflow.tenant_id == ctx.tenant_id, ApprovalWorkflow.deleted_at.is_(None))
            .order_by(ApprovalWorkflow.module.asc())
        )
    ).scalars().all()
    return [
        WorkflowConfigResponse(
            id=w.id,
            module=w.module,
            workflow_version=w.workflow_version,
            conditions_jsonb=dict(w.conditions_jsonb or {}),
            steps=list(w.steps_jsonb or []),
            sla_escalation_hours=w.sla_escalation_hours,
            delegation_rules_jsonb=dict(w.delegation_rules_jsonb or {}),
            is_active=w.is_active,
        )
        for w in rows
    ]


async def upsert_workflow_config(
    session: AsyncSession, ctx: TenantContext, payload: WorkflowConfigUpsertRequest
) -> WorkflowConfigResponse:
    existing = (
        await session.execute(
            select(ApprovalWorkflow).where(
                ApprovalWorkflow.tenant_id == ctx.tenant_id,
                ApprovalWorkflow.module == payload.module,
                ApprovalWorkflow.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    steps_raw = [s.model_dump() for s in payload.steps]

    if existing is None:
        wf = ApprovalWorkflow(
            tenant_id=ctx.tenant_id,
            module=payload.module,
            workflow_version=1,
            conditions_jsonb=payload.conditions_jsonb,
            steps_jsonb=steps_raw,
            sla_escalation_hours=payload.sla_escalation_hours,
            delegation_rules_jsonb=payload.delegation_rules_jsonb,
            is_active=True,
            created_by=ctx.identity_id,
            updated_by=ctx.identity_id,
        )
        session.add(wf)
    else:
        wf = existing
        # Increment workflow_version so in-flight pinned approval_instances stay unaffected (BUG-006)
        wf.workflow_version += 1
        wf.conditions_jsonb = payload.conditions_jsonb
        wf.steps_jsonb = steps_raw
        wf.sla_escalation_hours = payload.sla_escalation_hours
        wf.delegation_rules_jsonb = payload.delegation_rules_jsonb
        wf.updated_by = ctx.identity_id

    await session.flush()
    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action="builders.workflow.upserted",
        entity_type="approval_workflow",
        entity_id=wf.id,
        after_jsonb={"module": wf.module, "workflow_version": wf.workflow_version},
    )
    return WorkflowConfigResponse(
        id=wf.id,
        module=wf.module,
        workflow_version=wf.workflow_version,
        conditions_jsonb=dict(wf.conditions_jsonb),
        steps=list(wf.steps_jsonb),
        sla_escalation_hours=wf.sla_escalation_hours,
        delegation_rules_jsonb=dict(wf.delegation_rules_jsonb),
        is_active=wf.is_active,
    )


async def simulate_workflow_by_id(
    session: AsyncSession,
    ctx: TenantContext,
    workflow_id: uuid.UUID,
    payload: WorkflowSimulateRequest,
) -> WorkflowSimulateResponse:
    wf = (
        await session.execute(
            select(ApprovalWorkflow).where(
                ApprovalWorkflow.tenant_id == ctx.tenant_id,
                ApprovalWorkflow.id == workflow_id,
                ApprovalWorkflow.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if wf is None:
        raise NotFoundError("Approval workflow configuration not found.")

    sim = simulate_conditional_workflow(
        conditions_jsonb=dict(wf.conditions_jsonb or {}),
        steps_jsonb=list(wf.steps_jsonb or []),
        sample_context=payload.sample_context,
        delegation_rules_jsonb=dict(wf.delegation_rules_jsonb or {}),
        default_sla_hours=wf.sla_escalation_hours,
    )
    return WorkflowSimulateResponse(
        workflow_id=wf.id,
        workflow_version=wf.workflow_version,
        workflow_matched=sim.workflow_matched,
        active_steps=[
            WorkflowSimulateStepResponse(
                step_no=s.step_no,
                approver_role=s.approver_role,
                resolved_role_after_ooo=s.resolved_role_after_ooo,
                triggered=s.triggered,
                reason=s.reason,
                sla_hours=s.sla_hours,
            )
            for s in sim.active_steps
        ],
        skipped_steps=[
            WorkflowSimulateStepResponse(
                step_no=s.step_no,
                approver_role=s.approver_role,
                resolved_role_after_ooo=s.resolved_role_after_ooo,
                triggered=s.triggered,
                reason=s.reason,
                sla_hours=s.sla_hours,
            )
            for s in sim.skipped_steps
        ],
    )


async def list_custom_fields(
    session: AsyncSession, ctx: TenantContext, entity_type: str | None = None
) -> list[CustomFieldResponse]:
    stmt = select(CustomFieldDefinition).where(
        CustomFieldDefinition.tenant_id == ctx.tenant_id,
        CustomFieldDefinition.deleted_at.is_(None),
    )
    if entity_type:
        stmt = stmt.where(CustomFieldDefinition.entity_type == entity_type)
    rows = (await session.execute(stmt)).scalars().all()
    return [
        CustomFieldResponse(
            id=f.id,
            entity_type=f.entity_type,
            field_key=f.field_key,
            label=f.label,
            field_type=f.field_type,
            options=list(f.options_jsonb or []),
            is_required=f.is_required,
            is_active=f.is_active,
        )
        for f in rows
    ]


async def create_custom_field(
    session: AsyncSession, ctx: TenantContext, payload: CustomFieldCreateRequest
) -> CustomFieldResponse:
    if payload.field_type == "dropdown" and len(payload.options) < 1:
        raise ValidationError("Dropdown custom fields require at least one option.")

    cf = CustomFieldDefinition(
        tenant_id=ctx.tenant_id,
        entity_type=payload.entity_type,
        field_key=payload.field_key.strip().lower(),
        label=payload.label.strip(),
        field_type=payload.field_type,
        options_jsonb=[opt.strip() for opt in payload.options if opt.strip()],
        is_required=payload.is_required,
        is_active=True,
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(cf)
    await session.flush()
    return CustomFieldResponse(
        id=cf.id,
        entity_type=cf.entity_type,
        field_key=cf.field_key,
        label=cf.label,
        field_type=cf.field_type,
        options=list(cf.options_jsonb),
        is_required=cf.is_required,
        is_active=cf.is_active,
    )
