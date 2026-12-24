"""Duty-window math: midnight crossing, accept windows, and punch attribution."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

DEFAULT_EARLY_IN_MINS = 120
DEFAULT_LATE_OUT_MINS = 240
DEFAULT_DEBOUNCE_MINS = 2


def crosses_midnight(shift_start: time, shift_end: time) -> bool:
    """True when the shift ends on the next calendar date, including 15:00-00:00."""
    return shift_end <= shift_start


def duty_end_datetime(
    work_date: date,
    shift_start: time,
    shift_end: time,
    tz: ZoneInfo,
) -> datetime:
    end_date = work_date + timedelta(days=1) if crosses_midnight(shift_start, shift_end) else work_date
    return datetime.combine(end_date, shift_end, tzinfo=tz)


def duty_window(
    *,
    work_date: date,
    shift_start: time,
    shift_end: time,
    early_in_mins: int,
    late_out_mins: int,
    tz: ZoneInfo,
) -> tuple[datetime, datetime]:
    start_dt = datetime.combine(work_date, shift_start, tzinfo=tz)
    end_dt = duty_end_datetime(work_date, shift_start, shift_end, tz)
    return (
        start_dt - timedelta(minutes=early_in_mins),
        end_dt + timedelta(minutes=late_out_mins),
    )


def window_contains(punch_local: datetime, window: tuple[datetime, datetime]) -> bool:
    start, end = window
    return start <= punch_local <= end


@dataclass(frozen=True)
class DutyCandidate:
    work_date: date
    shift_id: uuid.UUID | None
    window: tuple[datetime, datetime] | None
    unassigned: bool


@dataclass(frozen=True)
class PunchAttribution:
    work_date: date
    shift_id: uuid.UUID | None
    outside_window: bool
    unassigned_shift: bool


def attribute_punch(
    *,
    punch_local: datetime,
    yesterday: DutyCandidate,
    today: DutyCandidate,
    yesterday_open_in: bool,
) -> PunchAttribution:
    """Attach a punch to yesterday or today using duty windows and the open-IN tie-break."""
    local_date = punch_local.date()
    in_yesterday = yesterday.window is not None and window_contains(punch_local, yesterday.window)
    in_today = today.window is not None and window_contains(punch_local, today.window)

    if in_yesterday and in_today:
        chosen = yesterday if yesterday_open_in else today
        return PunchAttribution(
            work_date=chosen.work_date,
            shift_id=chosen.shift_id,
            outside_window=False,
            unassigned_shift=chosen.unassigned,
        )
    if in_yesterday:
        return PunchAttribution(
            work_date=yesterday.work_date,
            shift_id=yesterday.shift_id,
            outside_window=False,
            unassigned_shift=yesterday.unassigned,
        )
    if in_today:
        return PunchAttribution(
            work_date=today.work_date,
            shift_id=today.shift_id,
            outside_window=False,
            unassigned_shift=today.unassigned,
        )

    return PunchAttribution(
        work_date=local_date,
        shift_id=today.shift_id,
        outside_window=True,
        unassigned_shift=today.unassigned or today.shift_id is None,
    )


def active_duty_work_date(
    *,
    now_local: datetime,
    yesterday: DutyCandidate,
    today: DutyCandidate,
    yesterday_open_in: bool,
) -> date:
    """Keep the today card on the duty that is still open, using the overlap tie-break."""
    in_yesterday = yesterday.window is not None and window_contains(now_local, yesterday.window)
    in_today = today.window is not None and window_contains(now_local, today.window)
    if in_yesterday and in_today:
        return yesterday.work_date if yesterday_open_in else today.work_date
    if in_yesterday:
        return yesterday.work_date
    if in_today:
        return today.work_date
    return now_local.date()
