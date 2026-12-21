"""Expense & Reimbursement Service: Categories, Claims, Manager -> Finance Verification."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from src.employees.models import Employee
from src.expenses.engine import (
    ExpenseCategoryRule,
    ExpenseLineCheckInput,
    evaluate_expense_policy,
    resolve_open_reimbursement_period,
)
from src.expenses.models import ExpenseCategory, ExpenseClaim, ExpenseClaimItem
from src.expenses.schemas import (
    ExpenseCategoryCreateRequest,
    ExpenseCategoryResponse,
    ExpenseClaimCreateRequest,
    ExpenseClaimResponse,
    ExpenseFinanceVerifyRequest,
    ExpenseLineResponse,
    ExpenseManagerDecisionRequest,
)
from src.identity.dependencies import (
    build_employee_target_context,
    load_actor_grants,
    load_actor_reporting_sets,
)
from src.identity.rbac import evaluate_tuple_permission
from src.identity.service import write_audit_log
from src.notifications.service import dispatch_notification
from src.payroll.models import DisbursementBatch, PayrollAdhocInput, PayrollRun

ZERO = Decimal("0.00")


async def list_categories(
    session: AsyncSession, ctx: TenantContext
) -> list[ExpenseCategoryResponse]:
    rows = (
        await session.execute(
            select(ExpenseCategory).where(
                ExpenseCategory.tenant_id == ctx.tenant_id,
                ExpenseCategory.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    return [
        ExpenseCategoryResponse(
            id=c.id,
            code=c.code,
            name=c.name,
            max_per_claim=c.max_per_claim,
            max_monthly=c.max_monthly,
            receipt_required_above=c.receipt_required_above,
            hard_block_over_limit=c.hard_block_over_limit,
            is_active=c.is_active,
        )
        for c in rows
    ]


async def create_category(
    session: AsyncSession, ctx: TenantContext, payload: ExpenseCategoryCreateRequest
) -> ExpenseCategoryResponse:
    cat = ExpenseCategory(
        tenant_id=ctx.tenant_id,
        code=payload.code.strip().upper(),
        name=payload.name.strip(),
        max_per_claim=payload.max_per_claim,
        max_monthly=payload.max_monthly,
        receipt_required_above=payload.receipt_required_above,
        hard_block_over_limit=payload.hard_block_over_limit,
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(cat)
    await session.flush()
    return ExpenseCategoryResponse(
        id=cat.id,
        code=cat.code,
        name=cat.name,
        max_per_claim=cat.max_per_claim,
        max_monthly=cat.max_monthly,
        receipt_required_above=cat.receipt_required_above,
        hard_block_over_limit=cat.hard_block_over_limit,
        is_active=cat.is_active,
    )


async def submit_expense_claim(
    session: AsyncSession, ctx: TenantContext, payload: ExpenseClaimCreateRequest
) -> ExpenseClaimResponse:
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

    cat_ids = {ln.category_id for ln in payload.items}
    cats_raw = (
        await session.execute(
            select(ExpenseCategory).where(
                ExpenseCategory.tenant_id == ctx.tenant_id,
                ExpenseCategory.id.in_(cat_ids),
                ExpenseCategory.is_active.is_(True),
                ExpenseCategory.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    cat_map = {
        c.id: ExpenseCategoryRule(
            id=c.id,
            code=c.code,
            max_per_claim=c.max_per_claim,
            max_monthly=c.max_monthly,
            receipt_required_above=c.receipt_required_above,
            hard_block_over_limit=c.hard_block_over_limit,
        )
        for c in cats_raw
    }
    if len(cat_map) != len(cat_ids):
        raise NotFoundError("One or more expense categories were not found.")

    ref_date = payload.items[0].expense_date
    month_start = date(ref_date.year, ref_date.month, 1)
    prior_items = (
        await session.execute(
            select(ExpenseClaimItem)
            .join(
                ExpenseClaim,
                (ExpenseClaim.id == ExpenseClaimItem.claim_id)
                & (ExpenseClaim.tenant_id == ExpenseClaimItem.tenant_id),
            )
            .where(
                ExpenseClaim.tenant_id == ctx.tenant_id,
                ExpenseClaim.employee_id == emp.id,
                ExpenseClaim.status != "rejected",
                ExpenseClaimItem.expense_date >= month_start,
            )
        )
    ).scalars().all()

    monthly_spend: dict[uuid.UUID, Decimal] = {}
    existing_sigs: set[tuple[uuid.UUID, date, Decimal]] = set()
    for pi in prior_items:
        monthly_spend[pi.category_id] = monthly_spend.get(pi.category_id, ZERO) + pi.amount
        existing_sigs.add((pi.category_id, pi.expense_date, pi.amount))

    check = evaluate_expense_policy(
        [
            ExpenseLineCheckInput(
                category_id=ln.category_id,
                expense_date=ln.expense_date,
                amount=ln.amount,
                has_receipt=bool(ln.receipt_s3_key),
            )
            for ln in payload.items
        ],
        categories=cat_map,
        existing_monthly_spend_by_category=monthly_spend,
        existing_receipt_signatures=existing_sigs,
    )

    total_amt = sum((ln.amount for ln in payload.items), ZERO)
    claim_no = f"EXP-{datetime.now(UTC).year}-{str(uuid.uuid4())[:6].upper()}"
    claim = ExpenseClaim(
        tenant_id=ctx.tenant_id,
        employee_id=emp.id,
        claim_number=claim_no,
        total_amount=total_amt,
        approved_amount=ZERO,
        status="submitted",
        payout_mode="payroll",
        policy_warnings_jsonb=check.warnings,
        remarks=payload.remarks,
        created_by=ctx.identity_id,
        updated_by=ctx.identity_id,
    )
    session.add(claim)
    await session.flush()

    created_items: list[ExpenseClaimItem] = []
    for idx, ln in enumerate(payload.items):
        row = ExpenseClaimItem(
            tenant_id=ctx.tenant_id,
            claim_id=claim.id,
            category_id=ln.category_id,
            expense_date=ln.expense_date,
            amount=ln.amount,
            approved_amount=ln.amount,
            description=ln.description.strip(),
            receipt_s3_key=ln.receipt_s3_key,
            is_duplicate_flagged=idx in check.duplicate_indices,
        )
        session.add(row)
        created_items.append(row)
    await session.flush()
    return _to_claim_response(claim, emp, created_items)


async def list_expense_claims(
    session: AsyncSession, ctx: TenantContext
) -> list[ExpenseClaimResponse]:
    grants = await load_actor_grants(session, ctx)
    _actor_emp_id, direct_ids, subtree_ids = await load_actor_reporting_sets(session, ctx)
    stmt = (
        select(ExpenseClaim, Employee)
        .join(
            Employee,
            (Employee.id == ExpenseClaim.employee_id)
            & (Employee.tenant_id == ExpenseClaim.tenant_id),
        )
        .where(ExpenseClaim.tenant_id == ctx.tenant_id, ExpenseClaim.deleted_at.is_(None))
        .order_by(ExpenseClaim.created_at.desc())
    )
    rows = (await session.execute(stmt)).all()
    visible_pairs: list[tuple[ExpenseClaim, Employee]] = []
    for cl, emp in rows:
        target = build_employee_target_context(
            target_membership_id=emp.membership_id,
            target_entity_id=emp.legal_entity_id,
            target_branch_id=emp.branch_id,
            target_dept_id=emp.dept_id,
            target_emp_id=emp.id,
            direct_report_ids=direct_ids,
            subtree_ids=subtree_ids,
        )
        if evaluate_tuple_permission(
            grants,
            actor_membership_id=ctx.membership_id,
            required_permission="expense.view",
            target=target,
        ):
            visible_pairs.append((cl, emp))

    if not visible_pairs:
        return []

    claim_ids = [cl.id for cl, _e in visible_pairs]
    all_items = (
        await session.execute(
            select(ExpenseClaimItem).where(
                ExpenseClaimItem.tenant_id == ctx.tenant_id,
                ExpenseClaimItem.claim_id.in_(claim_ids),
            )
        )
    ).scalars().all()
    items_by_claim: dict[uuid.UUID, list[ExpenseClaimItem]] = {}
    for item in all_items:
        items_by_claim.setdefault(item.claim_id, []).append(item)

    return [_to_claim_response(cl, emp, items_by_claim.get(cl.id, [])) for cl, emp in visible_pairs]


async def manager_decide_claim(
    session: AsyncSession,
    ctx: TenantContext,
    claim_id: uuid.UUID,
    payload: ExpenseManagerDecisionRequest,
) -> ExpenseClaimResponse:
    cl, emp, items = await _load_claim(session, ctx.tenant_id, claim_id)
    if cl.status != "submitted":
        raise ConflictError("Only submitted claims can be manager-reviewed.", code="INVALID_CLAIM_STATE")
    if emp.membership_id is not None and emp.membership_id == ctx.membership_id:
        raise ForbiddenError("Cannot self-approve your own expense claim.", code="SELF_APPROVAL_BLOCKED")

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
        required_permission="expense.approve",
        target=target,
    ):
        raise ForbiddenError("You do not have manager approval scope for this employee's expense claim.")

    cl.status = "manager_approved" if payload.decision == "approve" else "rejected"
    if payload.remarks:
        cl.remarks = payload.remarks
    cl.updated_by = ctx.identity_id

    if emp.membership_id is not None:
        await dispatch_notification(
            session=session,
            tenant_id=ctx.tenant_id,
            recipient_membership_id=emp.membership_id,
            event_type=f"expense.{cl.status}",
            title=f"Expense {cl.claim_number} {cl.status.replace('_', ' ')}",
            body=payload.remarks or f"Manager marked claim {cl.claim_number} as {cl.status}.",
        )
    await session.flush()
    return _to_claim_response(cl, emp, items)


async def finance_verify_claim(
    session: AsyncSession,
    ctx: TenantContext,
    claim_id: uuid.UUID,
    payload: ExpenseFinanceVerifyRequest,
) -> ExpenseClaimResponse:
    cl, emp, items = await _load_claim(session, ctx.tenant_id, claim_id)
    if cl.status != "manager_approved":
        raise ConflictError(
            "Claim must be manager_approved before Finance verification.",
            code="INVALID_CLAIM_STATE",
        )

    if payload.decision == "reject":
        cl.status = "rejected"
        cl.approved_amount = ZERO
    else:
        overrides = payload.line_approved_amounts or {}
        total_approved = ZERO
        for it in items:
            adj = overrides.get(str(it.id), it.amount)
            it.approved_amount = max(ZERO, min(it.amount, adj))
            total_approved += it.approved_amount
        cl.approved_amount = total_approved
        cl.payout_mode = payload.payout_mode
        cl.status = "finance_verified"

        # BUG-108: Queue into next unlocked pay period (payroll mode) or create off-cycle batch
        if payload.payout_mode == "payroll" and total_approved > ZERO:
            today = datetime.now(UTC).date()
            locked_rows = (
                await session.execute(
                    select(PayrollRun.pay_year, PayrollRun.pay_month).where(
                        PayrollRun.tenant_id == ctx.tenant_id,
                        PayrollRun.legal_entity_id == emp.legal_entity_id,
                        PayrollRun.is_dry_run.is_(False),
                        PayrollRun.status.in_(["approved_pre_disbursement", "disbursed_finalized"]),
                        PayrollRun.deleted_at.is_(None),
                    )
                )
            ).all()
            target_yr, target_mo = resolve_open_reimbursement_period(
                ref_year=today.year,
                ref_month=today.month,
                locked_periods={(int(r[0]), int(r[1])) for r in locked_rows},
            )
            session.add(
                PayrollAdhocInput(
                    tenant_id=ctx.tenant_id,
                    employee_id=emp.id,
                    pay_year=target_yr,
                    pay_month=target_mo,
                    component_code="EXP_REIMB",
                    component_name=f"Expense Reimbursement ({cl.claim_number})",
                    category="reimbursement",
                    amount=total_approved,
                    is_taxable=False,
                    remarks=f"Auto-queued from verified claim {cl.claim_number}",
                    created_by=ctx.identity_id,
                    updated_by=ctx.identity_id,
                )
            )
        elif payload.payout_mode == "off_cycle" and total_approved > ZERO:
            batch = DisbursementBatch(
                tenant_id=ctx.tenant_id,
                legal_entity_id=emp.legal_entity_id,
                payroll_run_id=None,
                batch_type="off_cycle_expense",
                bank_format="GENERIC_NEFT",
                total_items=1,
                total_amount=total_approved,
                status="generated",
                created_by=ctx.identity_id,
                updated_by=ctx.identity_id,
            )
            session.add(batch)
            await session.flush()
            cl.disbursement_batch_id = batch.id

    if payload.remarks:
        cl.remarks = payload.remarks
    cl.updated_by = ctx.identity_id
    await write_audit_log(
        session=session,
        tenant_id=ctx.tenant_id,
        actor_identity_id=ctx.identity_id,
        action=f"expense.finance.{payload.decision}",
        entity_type="expense_claim",
        entity_id=cl.id,
        after_jsonb={"approved_amount": str(cl.approved_amount), "payout_mode": cl.payout_mode},
    )
    await session.flush()
    return _to_claim_response(cl, emp, items)


async def _load_claim(
    session: AsyncSession, tenant_id: uuid.UUID, claim_id: uuid.UUID
) -> tuple[ExpenseClaim, Employee, list[ExpenseClaimItem]]:
    row = (
        await session.execute(
            select(ExpenseClaim, Employee)
            .join(
                Employee,
                (Employee.id == ExpenseClaim.employee_id)
                & (Employee.tenant_id == ExpenseClaim.tenant_id),
            )
            .where(
                ExpenseClaim.tenant_id == tenant_id,
                ExpenseClaim.id == claim_id,
                ExpenseClaim.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError("Expense claim not found.")
    cl, emp = row
    items = list(
        (
            await session.execute(
                select(ExpenseClaimItem).where(
                    ExpenseClaimItem.tenant_id == tenant_id,
                    ExpenseClaimItem.claim_id == cl.id,
                )
            )
        ).scalars().all()
    )
    return cl, emp, items


def _to_claim_response(
    cl: ExpenseClaim, emp: Employee, items: list[ExpenseClaimItem]
) -> ExpenseClaimResponse:
    return ExpenseClaimResponse(
        id=cl.id,
        claim_number=cl.claim_number,
        employee_id=cl.employee_id,
        emp_code=emp.emp_code,
        emp_name=f"{emp.first_name} {emp.last_name}".strip(),
        total_amount=cl.total_amount,
        approved_amount=cl.approved_amount,
        status=cl.status,
        payout_mode=cl.payout_mode,
        policy_warnings=list(cl.policy_warnings_jsonb or []),
        remarks=cl.remarks,
        items=[
            ExpenseLineResponse(
                id=i.id,
                category_id=i.category_id,
                expense_date=i.expense_date,
                amount=i.amount,
                approved_amount=i.approved_amount,
                description=i.description,
                receipt_s3_key=i.receipt_s3_key,
                is_duplicate_flagged=i.is_duplicate_flagged,
            )
            for i in items
        ],
        created_at=cl.created_at,
    )
