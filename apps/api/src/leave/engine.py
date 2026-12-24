"""Pure Leave Engine math: Sandwich rules, Cross-Month LWP split, Pro-rata Accruals & Eligibility."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from src.attendance.engine import is_weekly_off
from src.core.exceptions import ConflictError, ForbiddenError


@dataclass(frozen=True)
class LeaveCalculationResult:
    chargeable_days: Decimal
    sandwich_days: Decimal
    month_split: dict[str, Decimal]


LEAVE_SESSIONS = frozenset({"FULL", "FIRST_HALF", "SECOND_HALF"})


def normalize_leave_sessions(
    *,
    start_date: date,
    end_date: date,
    is_half_day: bool,
    start_session: str | None,
    end_session: str | None,
    require_session: bool = False,
) -> tuple[str, str, bool]:
    """Resolve first-half / second-half sessions. Legacy half-day rows stay first half."""
    start = (start_session or "FULL").upper()
    end = (end_session or "FULL").upper()
    if start not in LEAVE_SESSIONS or end not in LEAVE_SESSIONS:
        raise ConflictError(
            "Leave session must be full day, first half, or second half.", code="INVALID_LEAVE_SESSION"
        )
    if is_half_day and start == "FULL" and end == "FULL":
        if require_session:
            raise ConflictError(
                "Choose first half or second half for half-day leave.",
                code="LEAVE_SESSION_REQUIRED",
            )
        start = "FIRST_HALF"
        end = "FIRST_HALF"
    if start_date == end_date and start != end:
        raise ConflictError(
            "Single-day leave must use the same session on start and end.", code="INVALID_LEAVE_SESSION"
        )
    if start_date != end_date and start == "FIRST_HALF":
        raise ConflictError(
            "Multi-day leave can start on a second half, not a first half.",
            code="INVALID_LEAVE_SESSION",
        )
    if start_date != end_date and end == "SECOND_HALF":
        raise ConflictError(
            "Multi-day leave can end on a first half, not a second half.",
            code="INVALID_LEAVE_SESSION",
        )
    half = start != "FULL" or end != "FULL"
    return start, end, half


def occupied_halves(session: str) -> frozenset[str]:
    if session == "FIRST_HALF":
        return frozenset({"FIRST_HALF"})
    if session == "SECOND_HALF":
        return frozenset({"SECOND_HALF"})
    return frozenset({"FIRST_HALF", "SECOND_HALF"})


def leave_fraction_on_date(
    *,
    work_date: date,
    start_date: date,
    end_date: date,
    start_session: str,
    end_session: str,
    is_half_day: bool = False,
) -> Decimal:
    if work_date < start_date or work_date > end_date:
        return Decimal("0.00")
    start, end, _half = normalize_leave_sessions(
        start_date=start_date,
        end_date=end_date,
        is_half_day=is_half_day,
        start_session=start_session,
        end_session=end_session,
    )
    if start_date == end_date:
        session = start
    elif work_date == start_date:
        session = start
    elif work_date == end_date:
        session = end
    else:
        session = "FULL"
    return Decimal("0.50") if session != "FULL" else Decimal("1.00")


def leave_sessions_overlap(
    *,
    left_start: date,
    left_end: date,
    left_start_session: str,
    left_end_session: str,
    left_half: bool,
    right_start: date,
    right_end: date,
    right_start_session: str,
    right_end_session: str,
    right_half: bool,
) -> bool:
    cursor = max(left_start, right_start)
    last = min(left_end, right_end)
    while cursor <= last:
        left = occupied_halves(
            _session_on_date(cursor, left_start, left_end, left_start_session, left_end_session, left_half)
        )
        right = occupied_halves(
            _session_on_date(cursor, right_start, right_end, right_start_session, right_end_session, right_half)
        )
        if left & right:
            return True
        cursor += timedelta(days=1)
    return False


def _session_on_date(
    work_date: date,
    start_date: date,
    end_date: date,
    start_session: str,
    end_session: str,
    is_half_day: bool,
) -> str:
    start, end, _half = normalize_leave_sessions(
        start_date=start_date,
        end_date=end_date,
        is_half_day=is_half_day,
        start_session=start_session,
        end_session=end_session,
    )
    if start_date == end_date or work_date == start_date:
        return start
    if work_date == end_date:
        return end
    return "FULL"


def calculate_leave_chargeable_days(
    *,
    start_date: date,
    end_date: date,
    is_half_day: bool,
    sandwich_enabled: bool,
    holidays: set[date],
    weekly_off_config: dict[str, Any],
    start_session: str | None = None,
    end_session: str | None = None,
) -> LeaveCalculationResult:
    """Calculate net chargeable days, sandwich days, and YYYY-MM cross-month split (BUG-011)."""
    if end_date < start_date:
        raise ConflictError("Leave end date cannot precede start date.", code="INVALID_DATE_RANGE")

    start_session, end_session, half = normalize_leave_sessions(
        start_date=start_date,
        end_date=end_date,
        is_half_day=is_half_day,
        start_session=start_session,
        end_session=end_session,
    )

    if half and start_date == end_date:
        ym = start_date.strftime("%Y-%m")
        return LeaveCalculationResult(
            chargeable_days=Decimal("0.50"),
            sandwich_days=Decimal("0.00"),
            month_split={ym: Decimal("0.50")},
        )

    total_chargeable = Decimal("0.00")
    sandwich_days = Decimal("0.00")
    month_split: dict[str, Decimal] = {}

    cursor = start_date
    while cursor <= end_date:
        is_off = (cursor in holidays) or is_weekly_off(cursor, weekly_off_config)
        ym = cursor.strftime("%Y-%m")
        day_value = leave_fraction_on_date(
            work_date=cursor,
            start_date=start_date,
            end_date=end_date,
            start_session=start_session,
            end_session=end_session,
        )

        if not is_off:
            total_chargeable += day_value
            month_split[ym] = month_split.get(ym, Decimal("0.00")) + day_value
        elif sandwich_enabled:
            # Intervening off-days between working leave start and end count as sandwich days
            total_chargeable += Decimal("1.00")
            sandwich_days += Decimal("1.00")
            month_split[ym] = month_split.get(ym, Decimal("0.00")) + Decimal("1.00")

        cursor += timedelta(days=1)

    return LeaveCalculationResult(
        chargeable_days=total_chargeable,
        sandwich_days=sandwich_days,
        month_split=month_split,
    )


def calculate_pro_rata_accrual(
    *,
    annual_entitlement: Decimal,
    doj: date,
    year_start: date,
    year_end: date,
) -> Decimal:
    """Compute pro-rata entitlement for mid-year joiners rounded to nearest 0.50 day."""
    if doj <= year_start:
        return annual_entitlement
    if doj > year_end:
        return Decimal("0.00")

    total_days = Decimal(str((year_end - year_start).days + 1))
    remaining_days = Decimal(str((year_end - doj).days + 1))
    raw = (annual_entitlement * remaining_days) / total_days
    # Round to nearest 0.50 day
    halves = (raw * Decimal("2")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return (halves / Decimal("2")).quantize(Decimal("0.01"))


def validate_leave_eligibility(
    *,
    employee_status: str,
    employee_gender: str | None,
    tenure_days: int,
    eligibility_rules: dict[str, Any],
    requested_days: Decimal,
    requires_attachment_after_days: Decimal | None,
    has_attachment: bool,
) -> None:
    """Enforce probation, tenure, gender, and medical/supporting document triggers."""
    if eligibility_rules.get("exclude_probation") and employee_status == "probation":
        raise ForbiddenError("This leave type is not available during probation.", code="LEAVE_INELIGIBLE")

    min_tenure = int(eligibility_rules.get("min_tenure_days", 0))
    if tenure_days < min_tenure:
        raise ForbiddenError(
            f"Minimum {min_tenure} days tenure required for this leave type.",
            code="LEAVE_INELIGIBLE",
        )

    allowed_genders = eligibility_rules.get("genders")
    if allowed_genders:
        norm = (employee_gender or "").lower()
        if norm not in {str(g).lower() for g in allowed_genders}:
            raise ForbiddenError(
                "Employee does not meet gender eligibility for this leave type.",
                code="LEAVE_INELIGIBLE",
            )

    if (
        requires_attachment_after_days is not None
        and requested_days > requires_attachment_after_days
        and not has_attachment
    ):
        raise ConflictError(
            f"Supporting document required for leave exceeding {requires_attachment_after_days} day(s).",
            code="ATTACHMENT_REQUIRED",
        )
