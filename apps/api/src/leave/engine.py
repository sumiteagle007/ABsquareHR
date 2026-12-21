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


def calculate_leave_chargeable_days(
    *,
    start_date: date,
    end_date: date,
    is_half_day: bool,
    sandwich_enabled: bool,
    holidays: set[date],
    weekly_off_config: dict[str, Any],
) -> LeaveCalculationResult:
    """Calculate net chargeable days, sandwich days, and YYYY-MM cross-month split (BUG-011)."""
    if end_date < start_date:
        raise ConflictError("Leave end date cannot precede start date.", code="INVALID_DATE_RANGE")

    if is_half_day:
        if start_date != end_date:
            raise ConflictError("Half-day leave must start and end on the same date.", code="INVALID_HALF_DAY")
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

        if not is_off:
            total_chargeable += Decimal("1.00")
            month_split[ym] = month_split.get(ym, Decimal("0.00")) + Decimal("1.00")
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
