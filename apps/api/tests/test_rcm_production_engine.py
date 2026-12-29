"""Unit tests for RCM production math, PHI guards, and leave sessions."""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from src.core.exceptions import ConflictError
from src.leave.engine import (
    calculate_leave_chargeable_days,
    leave_fraction_on_date,
    leave_sessions_overlap,
    normalize_leave_sessions,
)
from src.production.engine import (
    aux_minutes_from_window,
    compute_production_metrics,
    earned_mins,
    expected_net_mins,
    guarded_pct,
    remarks_contain_phi,
    remarks_required,
    shift_duration_mins,
    validate_remarks,
)


def test_nine_hour_shift_expected_net_is_480_and_half_day_is_240() -> None:
    assert shift_duration_mins(time(8, 0), time(17, 0)) == 540
    assert shift_duration_mins(time(17, 0), time(2, 0)) == 540
    assert (
        expected_net_mins(
            shift_start=time(8, 0),
            shift_end=time(17, 0),
            standard_break_mins=60,
            leave_fraction=Decimal("0.00"),
            scheduled_work_day=True,
        )
        == 480
    )
    assert (
        expected_net_mins(
            shift_start=time(8, 0),
            shift_end=time(17, 0),
            standard_break_mins=60,
            leave_fraction=Decimal("0.50"),
            scheduled_work_day=True,
        )
        == 240
    )


def test_efficiency_and_utilization_are_null_when_denominators_are_zero() -> None:
    assert guarded_pct(10, 0) is None
    metrics = compute_production_metrics(
        worked_mins=0,
        break_mins=0,
        training_mins=0,
        downtime_mins=0,
        earned_total=Decimal("0.00"),
        expected_net=0,
        is_provisional=False,
        scheduled_work_day=False,
        has_work=False,
    )
    assert metrics.raw_efficiency_pct is None
    assert metrics.adjusted_efficiency_pct is None
    assert metrics.utilization_pct is None
    assert metrics.day_tag == "NON_PRODUCTION_DAY"


def test_unscheduled_work_day_keeps_null_utilization() -> None:
    metrics = compute_production_metrics(
        worked_mins=120,
        break_mins=0,
        training_mins=0,
        downtime_mins=0,
        earned_total=Decimal("60.00"),
        expected_net=0,
        is_provisional=False,
        scheduled_work_day=False,
        has_work=True,
    )
    assert metrics.utilization_pct is None
    assert metrics.day_tag == "UNSCHEDULED_WORK_DAY"
    assert metrics.adjusted_efficiency_pct == Decimal("50.00")


def test_earned_minutes_and_break_subtraction() -> None:
    assert earned_mins(Decimal("16"), Decimal("8")) == Decimal("120.00")
    metrics = compute_production_metrics(
        worked_mins=540,
        break_mins=60,
        training_mins=30,
        downtime_mins=0,
        earned_total=Decimal("450.00"),
        expected_net=480,
        is_provisional=False,
        scheduled_work_day=True,
        has_work=True,
    )
    assert metrics.net_productive_mins == 450
    assert metrics.adjusted_efficiency_pct == Decimal("100.00")
    assert metrics.utilization_pct == Decimal("93.75")


def test_remarks_required_only_after_duty_closes_and_ssn_is_rejected() -> None:
    assert remarks_required(is_provisional=True, net_productive_mins=100, expected_net=480) is False
    assert remarks_required(is_provisional=False, net_productive_mins=100, expected_net=480) is True
    assert remarks_contain_phi("Follow up 123-45-6789 later") is True
    with pytest.raises(ValueError):
        validate_remarks(remarks="too short", required=True)
    with pytest.raises(ValueError):
        validate_remarks(remarks="Need review for 123-45-6789", required=False)
    assert validate_remarks(remarks="Queue was down after lunch", required=True) == "Queue was down after lunch"


def test_leave_sessions_charge_halves_and_allow_complementary_overlap() -> None:
    half = calculate_leave_chargeable_days(
        start_date=date(2026, 12, 24),
        end_date=date(2026, 12, 24),
        is_half_day=True,
        sandwich_enabled=False,
        holidays=set(),
        weekly_off_config={"days": ["SUN"]},
        start_session="SECOND_HALF",
        end_session="SECOND_HALF",
    )
    assert half.chargeable_days == Decimal("0.50")

    multi = calculate_leave_chargeable_days(
        start_date=date(2026, 12, 24),
        end_date=date(2026, 12, 26),
        is_half_day=True,
        sandwich_enabled=False,
        holidays=set(),
        weekly_off_config={"days": []},
        start_session="SECOND_HALF",
        end_session="FIRST_HALF",
    )
    assert multi.chargeable_days == Decimal("2.00")
    assert leave_fraction_on_date(
        work_date=date(2026, 12, 24),
        start_date=date(2026, 12, 24),
        end_date=date(2026, 12, 26),
        start_session="SECOND_HALF",
        end_session="FIRST_HALF",
    ) == Decimal("0.50")

    assert (
        leave_sessions_overlap(
            left_start=date(2026, 12, 24),
            left_end=date(2026, 12, 24),
            left_start_session="FIRST_HALF",
            left_end_session="FIRST_HALF",
            left_half=True,
            right_start=date(2026, 12, 24),
            right_end=date(2026, 12, 24),
            right_start_session="SECOND_HALF",
            right_end_session="SECOND_HALF",
            right_half=True,
        )
        is False
    )
    assert (
        leave_sessions_overlap(
            left_start=date(2026, 12, 24),
            left_end=date(2026, 12, 24),
            left_start_session="FIRST_HALF",
            left_end_session="FIRST_HALF",
            left_half=True,
            right_start=date(2026, 12, 24),
            right_end=date(2026, 12, 24),
            right_start_session="FIRST_HALF",
            right_end_session="FIRST_HALF",
            right_half=True,
        )
        is True
    )


def test_new_half_day_requests_require_a_session() -> None:
    with pytest.raises(ConflictError):
        normalize_leave_sessions(
            start_date=date(2026, 12, 24),
            end_date=date(2026, 12, 24),
            is_half_day=True,
            start_session="FULL",
            end_session="FULL",
            require_session=True,
        )


def test_aux_window_requires_end_after_start() -> None:
    start = datetime(2026, 12, 29, 20, 36, tzinfo=ZoneInfo("Asia/Kolkata"))
    with pytest.raises(ValueError, match="after the start"):
        aux_minutes_from_window(start, start)


def test_night_shift_span_crosses_midnight() -> None:
    tz = ZoneInfo("Asia/Kolkata")
    start = datetime(2026, 12, 24, 17, 0, tzinfo=tz)
    end = datetime(2026, 12, 25, 2, 0, tzinfo=tz)
    assert int((end - start).total_seconds() // 60) == 540
