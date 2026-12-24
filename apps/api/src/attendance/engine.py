"""Pure attendance math: policy cascade, geofence, offline drift, weekly offs & cross-midnight shifts."""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Protocol


class PolicyLike(Protocol):
    scope_level: str
    scope_ref_id: uuid.UUID | None


_SCOPE_PRIORITY: dict[str, int] = {
    "employee": 4,
    "dept": 3,
    "branch": 2,
    "company": 1,
}


def resolve_effective_policy[T: PolicyLike](
    policies: list[T],
    *,
    employee_id: uuid.UUID,
    dept_id: uuid.UUID,
    branch_id: uuid.UUID,
) -> T | None:
    """Resolve most specific attendance policy: employee > dept > branch > company."""
    candidates: list[tuple[int, T]] = []
    for p in policies:
        if p.scope_level == "employee" and p.scope_ref_id == employee_id:
            candidates.append((_SCOPE_PRIORITY["employee"], p))
        elif p.scope_level == "dept" and p.scope_ref_id == dept_id:
            candidates.append((_SCOPE_PRIORITY["dept"], p))
        elif p.scope_level == "branch" and p.scope_ref_id == branch_id:
            candidates.append((_SCOPE_PRIORITY["branch"], p))
        elif p.scope_level == "company":
            candidates.append((_SCOPE_PRIORITY["company"], p))

    if not candidates:
        return None
    candidates.sort(key=lambda pair: pair[0], reverse=True)
    return candidates[0][1]


def haversine_distance_m(
    lat1: Decimal,
    lng1: Decimal,
    lat2: Decimal,
    lng2: Decimal,
) -> Decimal:
    """Calculate distance in meters between two GPS points as quantized Decimal."""
    earth_r_m = 6371000.0
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    dphi = math.radians(float(lat2 - lat1))
    dlambda = math.radians(float(lng2 - lng1))

    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * (math.sin(dlambda / 2.0) ** 2)
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return Decimal(str(earth_r_m * c)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def evaluate_offline_drift(
    *,
    client_punch_utc: datetime,
    server_received_utc: datetime,
    is_offline_synced: bool,
) -> tuple[int, str]:
    """Flag offline punches exceeding 5-minute clock drift for manager verification."""
    drift_mins = int(round(abs((server_received_utc - client_punch_utc).total_seconds()) / 60.0))
    if is_offline_synced and drift_mins > 5:
        return drift_mins, "needs_manager_review"
    return drift_mins, "verified"


_WEEKDAY_CODES = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")


def is_weekly_off(target_date: date, weekly_off_config: dict[str, Any]) -> bool:
    """Support fixed weekdays (e.g., SUN) and alternating Saturdays (e.g., 2nd & 4th SAT)."""
    day_code = _WEEKDAY_CODES[target_date.weekday()]
    fixed_days = {str(d).upper() for d in weekly_off_config.get("days", ["SUN"])}
    if day_code in fixed_days:
        return True

    alt_sats = [int(x) for x in weekly_off_config.get("alternating_saturdays", [])]
    if day_code == "SAT" and alt_sats:
        nth_sat = ((target_date.day - 1) // 7) + 1
        return nth_sat in alt_sats

    return False


def attribute_work_date(
    *,
    punch_local_dt: datetime,
    shift_start: time,
    shift_end: time,
    is_night_shift: bool,
) -> date:
    """Attribute cross-midnight Night Shift clock-outs (before shift_end + 4h buffer) to previous day."""
    # Clock math uses timestamps. The night flag is only an HR / payroll label.
    if shift_end > shift_start:
        return punch_local_dt.date()

    # Cross-midnight shift (e.g. 22:00 -> 06:00 or 15:00 -> 00:00)
    if shift_end <= shift_start:
        end_minutes = shift_end.hour * 60 + shift_end.minute + 240  # +4h OT buffer
        punch_minutes = punch_local_dt.hour * 60 + punch_local_dt.minute
        if punch_minutes <= end_minutes:
            return punch_local_dt.date() - timedelta(days=1)
    return punch_local_dt.date()


@dataclass(frozen=True)
class DailyComputationResult:
    status: str  # present | half_day | absent | missing_punch | holiday | wo
    worked_mins: int
    late_mins: int
    ot_mins: int


def compute_daily_attendance(
    punches_local: list[tuple[datetime, str]],
    *,
    work_date: date,
    shift_start: time,
    shift_end: time,
    is_night_shift: bool,
    grace_mins: int,
    min_full_day_mins: int,
    min_half_day_mins: int,
    ot_eligible: bool,
    ot_threshold_mins: int,
    pairing_mode: str,
    is_holiday: bool,
    is_weekly_off_day: bool,
) -> DailyComputationResult:
    """Evaluate daily attendance status, worked minutes, late arrival & OT."""
    if not punches_local:
        if is_holiday:
            return DailyComputationResult("holiday", 0, 0, 0)
        if is_weekly_off_day:
            return DailyComputationResult("wo", 0, 0, 0)
        return DailyComputationResult("absent", 0, 0, 0)

    ordered = sorted(punches_local, key=lambda p: p[0])

    if pairing_mode == "paired_hours":
        if len(ordered) % 2 != 0:
            return DailyComputationResult("missing_punch", 0, 0, 0)
        worked_mins = 0
        for idx in range(0, len(ordered), 2):
            delta = int((ordered[idx + 1][0] - ordered[idx][0]).total_seconds() // 60)
            worked_mins += max(0, delta)
    else:
        # first_last requires at least 2 punches (in + out) unless still open -> missing_punch
        if len(ordered) < 2:
            return DailyComputationResult("missing_punch", 0, 0, 0)
        worked_mins = max(0, int((ordered[-1][0] - ordered[0][0]).total_seconds() // 60))

    tzinfo = ordered[0][0].tzinfo
    shift_start_dt = datetime.combine(work_date, shift_start, tzinfo=tzinfo)
    shift_end_date = work_date + timedelta(days=1) if shift_end <= shift_start else work_date
    shift_end_dt = datetime.combine(shift_end_date, shift_end, tzinfo=tzinfo)
    scheduled_mins = max(0, int((shift_end_dt - shift_start_dt).total_seconds() // 60))

    arrival_delta = int((ordered[0][0] - shift_start_dt).total_seconds() // 60)
    late_mins = max(0, arrival_delta - grace_mins) if arrival_delta > grace_mins else 0

    ot_mins = 0
    if ot_eligible and worked_mins > scheduled_mins + ot_threshold_mins:
        ot_mins = worked_mins - scheduled_mins

    if worked_mins >= min_full_day_mins:
        status = "present"
    elif worked_mins >= min_half_day_mins:
        status = "half_day"
    else:
        status = "absent"

    return DailyComputationResult(status=status, worked_mins=worked_mins, late_mins=late_mins, ot_mins=ot_mins)
