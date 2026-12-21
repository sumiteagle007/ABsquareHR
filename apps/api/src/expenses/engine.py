"""Pure Expense Policy Limit Evaluator & Duplicate Receipt Guardrail (REQ-EXP-001..004)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from src.core.exceptions import ConflictError

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class ExpensePolicyCheckResult:
    warnings: list[str]
    duplicate_indices: set[int]


@dataclass(frozen=True)
class ExpenseCategoryRule:
    id: uuid.UUID
    code: str
    max_per_claim: Decimal | None
    max_monthly: Decimal | None
    receipt_required_above: Decimal
    hard_block_over_limit: bool


@dataclass(frozen=True)
class ExpenseLineCheckInput:
    category_id: uuid.UUID
    expense_date: date
    amount: Decimal
    has_receipt: bool


def evaluate_expense_policy(
    lines: list[ExpenseLineCheckInput],
    *,
    categories: dict[uuid.UUID, ExpenseCategoryRule],
    existing_monthly_spend_by_category: dict[uuid.UUID, Decimal],
    existing_receipt_signatures: set[tuple[uuid.UUID, date, Decimal]],
) -> ExpensePolicyCheckResult:
    """Validate receipt thresholds, per-claim/monthly caps & duplicate (cat, date, amount)."""
    warnings: list[str] = []
    duplicate_indices: set[int] = set()
    seen_in_claim: set[tuple[uuid.UUID, date, Decimal]] = set()
    claim_spend_by_cat: dict[uuid.UUID, Decimal] = {}

    for idx, line in enumerate(lines):
        cat = categories[line.category_id]
        if line.amount > cat.receipt_required_above and not line.has_receipt:
            raise ConflictError(
                f"Receipt upload is required for '{cat.code}' above INR {cat.receipt_required_above}.",
                code="EXPENSE_RECEIPT_REQUIRED",
            )

        sig = (line.category_id, line.expense_date, line.amount)
        if sig in existing_receipt_signatures or sig in seen_in_claim:
            duplicate_indices.add(idx)
            warnings.append(
                f"DUPLICATE_RECEIPT_WARNING:{cat.code}:{line.expense_date.isoformat()}:{line.amount}"
            )
        seen_in_claim.add(sig)

        claim_spend_by_cat[line.category_id] = (
            claim_spend_by_cat.get(line.category_id, ZERO) + line.amount
        )

    for cat_id, claim_amt in claim_spend_by_cat.items():
        cat = categories[cat_id]
        if cat.max_per_claim is not None and claim_amt > cat.max_per_claim:
            msg = (
                f"PER_CLAIM_CAP_EXCEEDED:{cat.code} "
                f"(claimed {claim_amt} > limit {cat.max_per_claim})"
            )
            if cat.hard_block_over_limit:
                raise ConflictError(msg, code="EXPENSE_POLICY_CAP_EXCEEDED")
            warnings.append(msg)

        if cat.max_monthly is not None:
            prior = existing_monthly_spend_by_category.get(cat_id, ZERO)
            if prior + claim_amt > cat.max_monthly:
                msg = (
                    f"MONTHLY_CAP_EXCEEDED:{cat.code} "
                    f"(month total {prior + claim_amt} > limit {cat.max_monthly})"
                )
                if cat.hard_block_over_limit:
                    raise ConflictError(msg, code="EXPENSE_POLICY_CAP_EXCEEDED")
                warnings.append(msg)

    return ExpensePolicyCheckResult(warnings=warnings, duplicate_indices=duplicate_indices)


def resolve_open_reimbursement_period(
    *,
    ref_year: int,
    ref_month: int,
    locked_periods: set[tuple[int, int]],
) -> tuple[int, int]:
    """BUG-108: Roll verified payroll expenses forward past already-locked pay periods."""
    yr, mo = ref_year, ref_month
    for _ in range(24):
        if (yr, mo) not in locked_periods:
            return yr, mo
        if mo == 12:
            yr += 1
            mo = 1
        else:
            mo += 1
    return yr, mo
