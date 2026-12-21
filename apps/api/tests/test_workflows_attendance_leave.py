"""Unit & guardrail tests for Sprint 3: Workflow Engine, Attendance Engine & Leave Engine."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo

import pytest

from src.attendance.engine import (
    attribute_work_date,
    compute_daily_attendance,
    evaluate_offline_drift,
    haversine_distance_m,
    is_weekly_off,
    resolve_effective_policy,
)
from src.core.exceptions import ConflictError, ForbiddenError
from src.leave.engine import (
    calculate_leave_chargeable_days,
    calculate_pro_rata_accrual,
    validate_leave_eligibility,
)
from src.leave.ledger import LeaveLedgerService, compute_available_balance, verify_ledger_integrity
from src.leave.models import LeaveBalance
from src.workflows.engine import compute_sla_aging, resolve_next_approver

IST = ZoneInfo("Asia/Kolkata")


def test_workflow_blocks_self_approval_and_falls_back_to_active_hr() -> None:
    requester = uuid.uuid4()
    inactive_mgr = uuid.uuid4()
    hr_head = uuid.uuid4()

    # Skips self-approval (requester) and inactive manager, falls back to HR Head
    chosen = resolve_next_approver(
        requester_membership_id=requester,
        candidate_approvers=[requester, inactive_mgr],
        active_membership_ids={requester, hr_head},
        hr_fallback_membership_id=hr_head,
    )
    assert chosen == hr_head

    # Raises ConflictError when only requester is active
    with pytest.raises(ConflictError) as exc_info:
        resolve_next_approver(
            requester_membership_id=requester,
            candidate_approvers=[requester],
            active_membership_ids={requester},
            hr_fallback_membership_id=requester,
        )
    assert exc_info.value.code == "NO_ELIGIBLE_APPROVER"


def test_workflow_sla_aging_tiers() -> None:
    now = datetime(2026, 12, 17, 10, 0, tzinfo=UTC)

    prio, overdue, label = compute_sla_aging(datetime(2026, 12, 15, 8, 0, tzinfo=UTC), now)
    assert prio == "critical"
    assert overdue is True
    assert "2d overdue" == label

    prio2, overdue2, label2 = compute_sla_aging(datetime(2026, 12, 17, 16, 0, tzinfo=UTC), now)
    assert prio2 == "high"
    assert overdue2 is False
    assert "Due in 6h" == label2

    prio3, overdue3, label3 = compute_sla_aging(datetime(2026, 12, 20, 10, 0, tzinfo=UTC), now)
    assert prio3 == "medium"
    assert overdue3 is False
    assert "Due in 3d" == label3


@dataclass
class _StubPolicy:
    name: str
    scope_level: str
    scope_ref_id: uuid.UUID | None


def test_attendance_policy_cascade_employee_wins_over_dept_branch_company() -> None:
    emp_id = uuid.uuid4()
    dept_id = uuid.uuid4()
    branch_id = uuid.uuid4()

    policies = [
        _StubPolicy("Company Default", "company", None),
        _StubPolicy("Branch Policy", "branch", branch_id),
        _StubPolicy("Dept Policy", "dept", dept_id),
        _StubPolicy("Emp Override", "employee", emp_id),
    ]

    effective = resolve_effective_policy(policies, employee_id=emp_id, dept_id=dept_id, branch_id=branch_id)
    assert effective is not None
    assert effective.name == "Emp Override"

    without_emp = resolve_effective_policy(
        policies[:-1],
        employee_id=emp_id,
        dept_id=dept_id,
        branch_id=branch_id,
    )
    assert without_emp is not None
    assert without_emp.name == "Dept Policy"


def test_geofence_haversine_and_offline_clock_drift() -> None:
    # Same spot in Bengaluru -> ~0 meters
    dist_same = haversine_distance_m(
        Decimal("12.9715987"),
        Decimal("77.5945627"),
        Decimal("12.9715987"),
        Decimal("77.5945627"),
    )
    assert dist_same == Decimal("0.00")

    # ~1 km north
    dist_far = haversine_distance_m(
        Decimal("12.9716000"),
        Decimal("77.5946000"),
        Decimal("12.9806000"),
        Decimal("77.5946000"),
    )
    assert dist_far > Decimal("900.00")

    # Drift > 5 mins flags needs_manager_review
    t_client = datetime(2026, 12, 17, 3, 30, tzinfo=UTC)
    t_server = datetime(2026, 12, 17, 3, 45, tzinfo=UTC)
    drift, status = evaluate_offline_drift(
        client_punch_utc=t_client,
        server_received_utc=t_server,
        is_offline_synced=True,
    )
    assert drift == 15
    assert status == "needs_manager_review"


def test_night_shift_cross_midnight_and_paired_hours_odd_punch() -> None:
    shift_start = time(22, 0)
    shift_end = time(6, 0)

    # Punch at 06:05 AM on Dec 18 belongs to Dec 17 Night Shift
    out_dt = datetime(2026, 12, 18, 6, 5, tzinfo=IST)
    work_day = attribute_work_date(
        punch_local_dt=out_dt,
        shift_start=shift_start,
        shift_end=shift_end,
        is_night_shift=True,
    )
    assert work_day == date(2026, 12, 17)

    in_dt = datetime(2026, 12, 17, 22, 10, tzinfo=IST)
    daily = compute_daily_attendance(
        [(in_dt, "in"), (out_dt, "out")],
        work_date=work_day,
        shift_start=shift_start,
        shift_end=shift_end,
        is_night_shift=True,
        grace_mins=15,
        min_full_day_mins=420,
        min_half_day_mins=240,
        ot_eligible=True,
        ot_threshold_mins=60,
        pairing_mode="first_last",
        is_holiday=False,
        is_weekly_off_day=False,
    )
    assert daily.status == "present"
    assert daily.worked_mins == 475
    assert daily.late_mins == 0

    # Odd number of punches in paired_hours mode -> missing_punch
    odd_res = compute_daily_attendance(
        [(in_dt, "in"), (datetime(2026, 12, 18, 1, 0, tzinfo=IST), "out"), (out_dt, "in")],
        work_date=work_day,
        shift_start=shift_start,
        shift_end=shift_end,
        is_night_shift=True,
        grace_mins=15,
        min_full_day_mins=420,
        min_half_day_mins=240,
        ot_eligible=False,
        ot_threshold_mins=60,
        pairing_mode="paired_hours",
        is_holiday=False,
        is_weekly_off_day=False,
    )
    assert odd_res.status == "missing_punch"


def test_alternating_second_and_fourth_saturdays() -> None:
    cfg = {"days": ["SUN"], "alternating_saturdays": [2, 4]}
    # December 2026: Dec 5 is 1st Sat, Dec 12 is 2nd Sat, Dec 19 is 3rd Sat, Dec 26 is 4th Sat
    assert is_weekly_off(date(2026, 12, 5), cfg) is False
    assert is_weekly_off(date(2026, 12, 12), cfg) is True
    assert is_weekly_off(date(2026, 12, 19), cfg) is False
    assert is_weekly_off(date(2026, 12, 26), cfg) is True
    assert is_weekly_off(date(2026, 12, 13), cfg) is True  # Sunday


def test_leave_sandwich_and_cross_month_split() -> None:
    # 2026-11-28 (4th Sat WO), 2026-11-29 (Sun WO), 2026-11-30 (Mon), 2026-12-01..03 (Tue-Thu)
    cfg = {"days": ["SUN"], "alternating_saturdays": [2, 4]}

    without_sandwich = calculate_leave_chargeable_days(
        start_date=date(2026, 11, 28),
        end_date=date(2026, 12, 3),
        is_half_day=False,
        sandwich_enabled=False,
        holidays=set(),
        weekly_off_config=cfg,
    )
    assert without_sandwich.sandwich_days == Decimal("0.00")
    assert without_sandwich.chargeable_days == Decimal("4.00")
    assert without_sandwich.month_split == {
        "2026-11": Decimal("1.00"),
        "2026-12": Decimal("3.00"),
    }

    with_sandwich = calculate_leave_chargeable_days(
        start_date=date(2026, 11, 28),
        end_date=date(2026, 12, 3),
        is_half_day=False,
        sandwich_enabled=True,
        holidays=set(),
        weekly_off_config=cfg,
    )
    assert with_sandwich.sandwich_days == Decimal("2.00")
    assert with_sandwich.chargeable_days == Decimal("6.00")
    assert with_sandwich.month_split == {
        "2026-11": Decimal("3.00"),
        "2026-12": Decimal("3.00"),
    }


def test_leave_pro_rata_eligibility_and_ledger_integrity() -> None:
    prorata = calculate_pro_rata_accrual(
        annual_entitlement=Decimal("12.00"),
        doj=date(2026, 7, 1),
        year_start=date(2026, 1, 1),
        year_end=date(2026, 12, 31),
    )
    assert prorata == Decimal("6.00")

    # Probation block on Earned Leave
    with pytest.raises(ForbiddenError) as exc_info:
        validate_leave_eligibility(
            employee_status="probation",
            employee_gender="male",
            tenure_days=45,
            eligibility_rules={"exclude_probation": True},
            requested_days=Decimal("2.00"),
            requires_attachment_after_days=None,
            has_attachment=False,
        )
    assert exc_info.value.code == "LEAVE_INELIGIBLE"

    # Sick leave attachment > 2 days
    with pytest.raises(ConflictError) as exc_att:
        validate_leave_eligibility(
            employee_status="active",
            employee_gender="female",
            tenure_days=200,
            eligibility_rules={},
            requested_days=Decimal("3.00"),
            requires_attachment_after_days=Decimal("2.00"),
            has_attachment=False,
        )
    assert exc_att.value.code == "ATTACHMENT_REQUIRED"

    assert verify_ledger_integrity(
        opening=Decimal("5.00"),
        ledger_deltas=[Decimal("1.00"), Decimal("-2.00"), Decimal("-0.50")],
        expected_available=Decimal("3.50"),
    )


@pytest.mark.asyncio
async def test_leave_ledger_rejects_insufficient_paid_balance() -> None:
    mock_bal = LeaveBalance(
        tenant_id=uuid.uuid4(),
        employee_id=uuid.uuid4(),
        leave_type_id=uuid.uuid4(),
        leave_year=2026,
        opening=Decimal("2.00"),
        accrued=Decimal("1.00"),
        used=Decimal("1.00"),
        pending=Decimal("1.00"),
        encashed=Decimal("0.00"),
        lapsed=Decimal("0.00"),
    )
    assert compute_available_balance(mock_bal) == Decimal("1.00")

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_bal
    session = AsyncMock()
    session.execute.return_value = mock_result

    with pytest.raises(ConflictError) as exc_info:
        await LeaveLedgerService.reserve_pending(
            session=session,
            tenant_id=mock_bal.tenant_id,
            employee_id=mock_bal.employee_id,
            leave_type_id=mock_bal.leave_type_id,
            leave_year=2026,
            days=Decimal("2.00"),
            is_paid=True,
            request_id=uuid.uuid4(),
            reason="Leave request reserve",
        )
    assert exc_info.value.code == "INSUFFICIENT_LEAVE_BALANCE"
