"""Duty-window attribution for Morning, Overlap, Evening, and Night shifts."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from src.attendance.duty import (
    DutyCandidate,
    active_duty_work_date,
    attribute_punch,
    crosses_midnight,
    duty_window,
)
from src.attendance.engine import attribute_work_date, compute_daily_attendance

IST = ZoneInfo("Asia/Kolkata")
DAY = date(2026, 12, 24)
NEXT = date(2026, 12, 25)


def _candidate(work_date: date, start: time, end: time) -> DutyCandidate:
    return DutyCandidate(
        work_date=work_date,
        shift_id=uuid.uuid4(),
        window=duty_window(
            work_date=work_date,
            shift_start=start,
            shift_end=end,
            early_in_mins=120,
            late_out_mins=240,
            tz=IST,
        ),
        unassigned=False,
    )


def test_crosses_midnight_covers_evening_and_night() -> None:
    assert crosses_midnight(time(8, 0), time(17, 0)) is False
    assert crosses_midnight(time(12, 0), time(21, 0)) is False
    assert crosses_midnight(time(15, 0), time(0, 0)) is True
    assert crosses_midnight(time(17, 0), time(2, 0)) is True


def test_evening_end_at_midnight_belongs_to_start_date() -> None:
    window = duty_window(
        work_date=DAY,
        shift_start=time(15, 0),
        shift_end=time(0, 0),
        early_in_mins=120,
        late_out_mins=240,
        tz=IST,
    )
    assert window[0] == datetime(2026, 12, 24, 13, 0, tzinfo=IST)
    assert window[1] == datetime(2026, 12, 25, 4, 0, tzinfo=IST)

    out_punch = datetime(2026, 12, 25, 0, 5, tzinfo=IST)
    attributed = attribute_punch(
        punch_local=out_punch,
        yesterday=_candidate(DAY, time(15, 0), time(0, 0)),
        today=_candidate(NEXT, time(15, 0), time(0, 0)),
        yesterday_open_in=True,
    )
    assert attributed.work_date == DAY
    assert attributed.outside_window is False


def test_night_shift_window_and_late_out() -> None:
    window = duty_window(
        work_date=DAY,
        shift_start=time(17, 0),
        shift_end=time(2, 0),
        early_in_mins=120,
        late_out_mins=240,
        tz=IST,
    )
    assert window[0] == datetime(2026, 12, 24, 15, 0, tzinfo=IST)
    assert window[1] == datetime(2026, 12, 25, 6, 0, tzinfo=IST)

    attributed = attribute_punch(
        punch_local=datetime(2026, 12, 25, 2, 10, tzinfo=IST),
        yesterday=_candidate(DAY, time(17, 0), time(2, 0)),
        today=_candidate(NEXT, time(17, 0), time(2, 0)),
        yesterday_open_in=True,
    )
    assert attributed.work_date == DAY


def test_morning_shift_stays_on_calendar_day() -> None:
    attributed = attribute_punch(
        punch_local=datetime(2026, 12, 24, 8, 5, tzinfo=IST),
        yesterday=_candidate(date(2026, 12, 23), time(8, 0), time(17, 0)),
        today=_candidate(DAY, time(8, 0), time(17, 0)),
        yesterday_open_in=False,
    )
    assert attributed.work_date == DAY
    assert attributed.outside_window is False


def test_overlap_tie_break_prefers_open_yesterday_in() -> None:
    # Night late-out ends at 06:00; Morning early-in also opens at 06:00.
    punch = datetime(2026, 12, 25, 6, 0, tzinfo=IST)
    yesterday = _candidate(DAY, time(17, 0), time(2, 0))
    today = _candidate(NEXT, time(8, 0), time(17, 0))
    with_open = attribute_punch(
        punch_local=punch, yesterday=yesterday, today=today, yesterday_open_in=True
    )
    without_open = attribute_punch(
        punch_local=punch, yesterday=yesterday, today=today, yesterday_open_in=False
    )
    assert with_open.work_date == DAY
    assert without_open.work_date == NEXT


def test_forgotten_out_past_late_out_does_not_close_previous_duty() -> None:
    attributed = attribute_punch(
        punch_local=datetime(2026, 12, 25, 6, 30, tzinfo=IST),
        yesterday=_candidate(DAY, time(17, 0), time(2, 0)),
        today=_candidate(NEXT, time(17, 0), time(2, 0)),
        yesterday_open_in=True,
    )
    assert attributed.work_date == NEXT
    assert attributed.outside_window is True


def test_unassigned_punch_is_flagged() -> None:
    unassigned = DutyCandidate(work_date=DAY, shift_id=None, window=None, unassigned=True)
    attributed = attribute_punch(
        punch_local=datetime(2026, 12, 24, 10, 0, tzinfo=IST),
        yesterday=DutyCandidate(
            work_date=date(2026, 12, 23), shift_id=None, window=None, unassigned=True
        ),
        today=unassigned,
        yesterday_open_in=False,
    )
    assert attributed.unassigned_shift is True
    assert attributed.outside_window is True
    assert attributed.work_date == DAY


def test_today_card_stays_on_open_night_duty() -> None:
    work_date = active_duty_work_date(
        now_local=datetime(2026, 12, 25, 1, 15, tzinfo=IST),
        yesterday=_candidate(DAY, time(17, 0), time(2, 0)),
        today=_candidate(NEXT, time(17, 0), time(2, 0)),
        yesterday_open_in=True,
    )
    assert work_date == DAY


def test_evening_clock_math_ignores_night_label() -> None:
    work_day = attribute_work_date(
        punch_local_dt=datetime(2026, 12, 25, 0, 10, tzinfo=IST),
        shift_start=time(15, 0),
        shift_end=time(0, 0),
        is_night_shift=False,
    )
    assert work_day == DAY
    daily = compute_daily_attendance(
        [
            (datetime(2026, 12, 24, 15, 5, tzinfo=IST), "in"),
            (datetime(2026, 12, 25, 0, 10, tzinfo=IST), "out"),
        ],
        work_date=DAY,
        shift_start=time(15, 0),
        shift_end=time(0, 0),
        is_night_shift=False,
        grace_mins=15,
        min_full_day_mins=480,
        min_half_day_mins=240,
        ot_eligible=False,
        ot_threshold_mins=30,
        pairing_mode="first_last",
        is_holiday=False,
        is_weekly_off_day=False,
    )
    assert daily.status == "present"
    assert daily.worked_mins == 545
