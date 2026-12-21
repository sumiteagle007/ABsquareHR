"""Sprint 6 (MVP 1B) tests: Expense Policy Caps, Disciplinary RBAC, Safe Letters & Workflow Simulator."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest

from src.builders.engine import simulate_conditional_workflow
from src.core.exceptions import ConflictError, ForbiddenError
from src.expenses.engine import (
    ExpenseCategoryRule,
    ExpenseLineCheckInput,
    evaluate_expense_policy,
)
from src.onboarding.service import assert_disciplinary_access, render_safe_letter


def test_expense_policy_caps_receipt_threshold_and_duplicate_guardrail() -> None:
    travel_id = uuid.uuid4()
    meal_id = uuid.uuid4()

    cats = {
        travel_id: ExpenseCategoryRule(
            id=travel_id,
            code="TRAVEL",
            max_per_claim=Decimal("5000.00"),
            max_monthly=Decimal("10000.00"),
            receipt_required_above=Decimal("500.00"),
            hard_block_over_limit=True,
        ),
        meal_id: ExpenseCategoryRule(
            id=meal_id,
            code="MEAL",
            max_per_claim=Decimal("1500.00"),
            max_monthly=Decimal("4000.00"),
            receipt_required_above=Decimal("200.00"),
            hard_block_over_limit=False,
        ),
    }

    # 1. Receipt required above ₹500
    with pytest.raises(ConflictError) as exc_rec:
        evaluate_expense_policy(
            [
                ExpenseLineCheckInput(
                    category_id=travel_id,
                    expense_date=date(2026, 12, 10),
                    amount=Decimal("850.00"),
                    has_receipt=False,
                )
            ],
            categories=cats,
            existing_monthly_spend_by_category={},
            existing_receipt_signatures=set(),
        )
    assert exc_rec.value.code == "EXPENSE_RECEIPT_REQUIRED"

    # 2. Hard block over monthly cap (prior 7500 + 3000 = 10500 > 10000)
    with pytest.raises(ConflictError) as exc_cap:
        evaluate_expense_policy(
            [
                ExpenseLineCheckInput(
                    category_id=travel_id,
                    expense_date=date(2026, 12, 12),
                    amount=Decimal("3000.00"),
                    has_receipt=True,
                )
            ],
            categories=cats,
            existing_monthly_spend_by_category={travel_id: Decimal("7500.00")},
            existing_receipt_signatures=set(),
        )
    assert exc_cap.value.code == "EXPENSE_POLICY_CAP_EXCEEDED"

    # 3. Soft warning over cap + duplicate receipt signature detection
    res = evaluate_expense_policy(
        [
            ExpenseLineCheckInput(
                category_id=meal_id,
                expense_date=date(2026, 12, 14),
                amount=Decimal("1800.00"),
                has_receipt=True,
            )
        ],
        categories=cats,
        existing_monthly_spend_by_category={},
        existing_receipt_signatures={(meal_id, date(2026, 12, 14), Decimal("1800.00"))},
    )
    assert 0 in res.duplicate_indices
    assert any("DUPLICATE_RECEIPT_WARNING" in w for w in res.warnings)
    assert any("PER_CLAIM_CAP_EXCEEDED" in w for w in res.warnings)


def test_disciplinary_vault_strictly_restricted_and_safe_letter_rendering() -> None:
    assert_disciplinary_access({"hr_head"})
    assert_disciplinary_access({"company_owner"})

    for disallowed in (
        {"company_admin"},
        {"hr_executive"},
        {"payroll_admin"},
        {"reporting_manager"},
        {"employee"},
    ):
        with pytest.raises(ForbiddenError) as exc:
            assert_disciplinary_access(disallowed)
        assert exc.value.code == "DISCIPLINARY_ACCESS_RESTRICTED"

    rendered = render_safe_letter(
        "Dear {{emp_name}}, your last working day is {{lwd}}.",
        {"emp_name": "Priya Nair", "lwd": "2026-12-31"},
    )
    assert rendered == "Dear Priya Nair, your last working day is 2026-12-31."


def test_conditional_workflow_dry_run_simulator_and_ooo_delegation() -> None:
    steps = [
        {"approver_role": "reporting_manager", "sla_hours": 24},
        {
            "approver_role": "hr_head",
            "sla_hours": 48,
            "condition": {"field": "days", "op": "gt", "value": 3},
        },
    ]

    short_leave = simulate_conditional_workflow(
        conditions_jsonb={},
        steps_jsonb=steps,
        sample_context={"days": 2},
        delegation_rules_jsonb={"ooo_delegates": {"reporting_manager": "dept_head"}},
    )
    assert short_leave.workflow_matched is True
    assert len(short_leave.active_steps) == 1
    assert short_leave.active_steps[0].resolved_role_after_ooo == "dept_head"
    assert len(short_leave.skipped_steps) == 1

    long_leave = simulate_conditional_workflow(
        conditions_jsonb={},
        steps_jsonb=steps,
        sample_context={"days": 6},
    )
    assert len(long_leave.active_steps) == 2
    assert [s.approver_role for s in long_leave.active_steps] == ["reporting_manager", "hr_head"]
