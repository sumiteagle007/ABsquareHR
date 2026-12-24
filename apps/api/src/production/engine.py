"""Pure RCM production math: duty span, breaks, aux, efficiency, and PHI guards."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
TWO_PLACES = Decimal("0.01")
DEFAULT_SHIFT_START = time(9, 30)
DEFAULT_SHIFT_END = time(18, 30)
DEFAULT_STANDARD_BREAK_MINS = 60


def normalize_name(value: str) -> str:
    return " ".join(value.strip().lower().split())


def shift_duration_mins(shift_start: time, shift_end: time) -> int:
    start_m = shift_start.hour * 60 + shift_start.minute
    end_m = shift_end.hour * 60 + shift_end.minute
    if end_m <= start_m:
        end_m += 24 * 60
    return end_m - start_m


def expected_net_mins(
    *,
    shift_start: time | None,
    shift_end: time | None,
    standard_break_mins: int,
    leave_fraction: Decimal,
    scheduled_work_day: bool,
) -> int:
    """Full day uses duration minus standard break. Half-day leave keeps half the break."""
    if not scheduled_work_day or leave_fraction >= Decimal("1.00"):
        return 0
    start = shift_start or DEFAULT_SHIFT_START
    end = shift_end or DEFAULT_SHIFT_END
    duration = shift_duration_mins(start, end)
    full = max(0, duration - standard_break_mins)
    if leave_fraction >= Decimal("0.50"):
        return max(0, (duration // 2) - (standard_break_mins // 2))
    return full


def first_last_span_mins(punches: list[datetime]) -> int:
    if len(punches) < 2:
        return 0
    ordered = sorted(punches)
    return max(0, int((ordered[-1] - ordered[0]).total_seconds() // 60))


def provisional_elapsed_mins(
    *,
    first_in: datetime | None,
    now: datetime,
    shift_duration: int,
) -> int:
    if first_in is None:
        return 0
    elapsed = max(0, int((now - first_in).total_seconds() // 60))
    return min(elapsed, max(0, shift_duration))


def break_minutes_from_seconds(total_seconds: int) -> int:
    return max(0, int(round(total_seconds / 60.0)))


def intervals_overlap(start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime) -> bool:
    return start_a < end_b and start_b < end_a


def earned_mins(qty: Decimal, target_snapshot: Decimal) -> Decimal:
    if target_snapshot <= 0:
        return Decimal("0.00")
    return (qty * (Decimal("60") / target_snapshot)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def guarded_pct(numerator: Decimal | int, denominator: Decimal | int) -> Decimal | None:
    den = Decimal(str(denominator))
    if den <= 0:
        return None
    num = Decimal(str(numerator))
    return ((num / den) * Decimal("100")).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def remarks_contain_phi(remarks: str | None) -> bool:
    if not remarks:
        return False
    return SSN_PATTERN.search(remarks) is not None


def remarks_required(*, is_provisional: bool, net_productive_mins: int, expected_net: int) -> bool:
    return (not is_provisional) and expected_net > 0 and net_productive_mins < expected_net


def validate_remarks(*, remarks: str | None, required: bool) -> str | None:
    text = (remarks or "").strip()
    if remarks_contain_phi(text):
        raise ValueError("Remarks cannot contain Social Security numbers or similar identifiers.")
    if required and len(text) < 10:
        raise ValueError("Remarks of at least 10 characters are required when net hours are below expected.")
    return text or None


@dataclass(frozen=True)
class ProductionMetrics:
    worked_mins: int
    break_mins: int
    training_mins: int
    downtime_mins: int
    net_productive_mins: int
    total_earned_mins: Decimal
    expected_net_mins: int
    raw_efficiency_pct: Decimal | None
    adjusted_efficiency_pct: Decimal | None
    utilization_pct: Decimal | None
    is_provisional: bool
    day_tag: str


def compute_production_metrics(
    *,
    worked_mins: int,
    break_mins: int,
    training_mins: int,
    downtime_mins: int,
    earned_total: Decimal,
    expected_net: int,
    is_provisional: bool,
    scheduled_work_day: bool,
    has_work: bool,
) -> ProductionMetrics:
    available = max(0, worked_mins - break_mins)
    aux = min(available, max(0, training_mins) + max(0, downtime_mins))
    training = min(max(0, training_mins), aux)
    downtime = max(0, aux - training)
    net = max(0, available - aux)
    raw = guarded_pct(earned_total, available)
    adjusted = guarded_pct(earned_total, net)
    utilization = guarded_pct(net, expected_net)
    if not scheduled_work_day and not has_work:
        tag = "NON_PRODUCTION_DAY"
    elif not scheduled_work_day and has_work:
        tag = "UNSCHEDULED_WORK_DAY"
    elif expected_net == 0 and not has_work:
        tag = "NON_PRODUCTION_DAY"
    else:
        tag = "NONE"
    return ProductionMetrics(
        worked_mins=worked_mins,
        break_mins=break_mins,
        training_mins=training,
        downtime_mins=downtime,
        net_productive_mins=net,
        total_earned_mins=earned_total.quantize(TWO_PLACES, rounding=ROUND_HALF_UP),
        expected_net_mins=expected_net,
        raw_efficiency_pct=raw,
        adjusted_efficiency_pct=adjusted,
        utilization_pct=utilization,
        is_provisional=is_provisional,
        day_tag=tag,
    )


def aux_minutes_from_window(start: datetime, end: datetime) -> int:
    if end <= start:
        raise ValueError("Auxiliary end time must be after the start time.")
    return max(1, int((end - start).total_seconds() // 60))


def window_end_or_default(start: datetime, minutes: int) -> datetime:
    return start + timedelta(minutes=minutes)
