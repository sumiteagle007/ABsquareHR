"""Pure Decimal Performance Management Engine: Weighted KPIs, Cycle Guards, Calibration & Increments."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from src.core.exceptions import ConflictError, ValidationError

ZERO = Decimal("0.00")
HUNDRED = Decimal("100.00")
TWO_PLACES = Decimal("0.01")

CYCLE_LIFECYCLE_ORDER: tuple[str, ...] = (
    "draft",
    "goal_setting",
    "review_open",
    "calibration",
    "published",
    "closed",
)

DEFAULT_5PT_RATING_BANDS: list[dict[str, str]] = [
    {"min": "4.50", "max": "5.00", "code": "outstanding", "label": "Outstanding"},
    {
        "min": "3.75",
        "max": "4.49",
        "code": "exceeds_expectations",
        "label": "Exceeds Expectations",
    },
    {"min": "2.75", "max": "3.74", "code": "meets_expectations", "label": "Meets Expectations"},
    {"min": "2.00", "max": "2.74", "code": "needs_improvement", "label": "Needs Improvement"},
    {"min": "1.00", "max": "1.99", "code": "unsatisfactory", "label": "Unsatisfactory"},
]

DEFAULT_10PT_RATING_BANDS: list[dict[str, str]] = [
    {"min": "9.00", "max": "10.00", "code": "outstanding", "label": "Outstanding"},
    {
        "min": "7.50",
        "max": "8.99",
        "code": "exceeds_expectations",
        "label": "Exceeds Expectations",
    },
    {"min": "5.50", "max": "7.49", "code": "meets_expectations", "label": "Meets Expectations"},
    {"min": "4.00", "max": "5.49", "code": "needs_improvement", "label": "Needs Improvement"},
    {"min": "1.00", "max": "3.99", "code": "unsatisfactory", "label": "Unsatisfactory"},
]


def default_rating_bands(rating_scale_max: int = 5) -> list[dict[str, str]]:
    if rating_scale_max == 10:
        return [dict(b) for b in DEFAULT_10PT_RATING_BANDS]
    if rating_scale_max == 5:
        return [dict(b) for b in DEFAULT_5PT_RATING_BANDS]
    raise ValidationError(
        "rating_scale_max must be either 5 or 10.",
        code="INVALID_RATING_SCALE",
    )


def validate_cycle_status_transition(current_status: str, target_status: str) -> str:
    """Enforce monotonic forward progression of performance review cycles."""
    curr = current_status.strip().lower()
    tgt = target_status.strip().lower()
    if tgt not in CYCLE_LIFECYCLE_ORDER:
        raise ValidationError(
            f"Unknown performance cycle status '{target_status}'.",
            code="INVALID_CYCLE_STATUS",
        )
    if curr == "closed" and tgt != "closed":
        raise ConflictError(
            "A closed performance cycle cannot be reopened.",
            code="CYCLE_ALREADY_CLOSED",
        )
    if curr in CYCLE_LIFECYCLE_ORDER:
        curr_idx = CYCLE_LIFECYCLE_ORDER.index(curr)
        tgt_idx = CYCLE_LIFECYCLE_ORDER.index(tgt)
        if tgt_idx < curr_idx:
            raise ConflictError(
                f"Cannot move cycle backward from '{curr}' to '{tgt}'.",
                code="CYCLE_BACKWARD_TRANSITION_BLOCKED",
            )
    return tgt


def validate_goal_weightage_budget(
    existing_active_weights: list[Decimal],
    new_weight: Decimal,
) -> Decimal:
    """Ensure individual goal weight is (0, 100] and total active cycle weight <= 100.00%."""
    if new_weight <= ZERO or new_weight > HUNDRED:
        raise ValidationError(
            "Goal weightage must be greater than 0.00 and at most 100.00.",
            code="INVALID_GOAL_WEIGHTAGE",
        )
    total = (sum(existing_active_weights, ZERO) + new_weight).quantize(
        TWO_PLACES, rounding=ROUND_HALF_UP
    )
    if total > HUNDRED:
        raise ConflictError(
            f"Total active goal weightage ({total}%) cannot exceed 100.00%.",
            code="WEIGHTAGE_EXCEEDS_100",
        )
    return total


def compute_goal_progress_pct(achieved_value: Decimal, target_value: Decimal) -> Decimal:
    """Compute clamped 0.00..100.00 KPI achievement percentage."""
    if target_value <= ZERO:
        raise ValidationError(
            "Goal target_value must be greater than zero.",
            code="INVALID_GOAL_TARGET",
        )
    if achieved_value <= ZERO:
        return ZERO
    raw_pct = ((achieved_value * HUNDRED) / target_value).quantize(
        TWO_PLACES, rounding=ROUND_HALF_UP
    )
    return min(HUNDRED, raw_pct)


def validate_rating_in_scale(rating: Decimal, rating_scale_max: int = 5) -> Decimal:
    """Validate that a self, manager, peer, or calibrated rating fits [1.00, scale_max]."""
    if rating_scale_max not in (5, 10):
        raise ValidationError("rating_scale_max must be 5 or 10.", code="INVALID_RATING_SCALE")
    upper = Decimal(f"{rating_scale_max}.00")
    if rating < Decimal("1.00") or rating > upper:
        raise ValidationError(
            f"Rating {rating} must be between 1.00 and {upper}.",
            code="INVALID_PERFORMANCE_RATING",
        )
    return rating.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def compute_weighted_goal_score(
    weighted_scores: list[tuple[Decimal, Decimal]],
    rating_scale_max: int = 5,
) -> Decimal | None:
    """Compute normalized weighted average across (weightage, rating) pairs."""
    if not weighted_scores:
        return None
    total_weight = ZERO
    weighted_sum = ZERO
    for weight, rating in weighted_scores:
        if weight <= ZERO:
            raise ValidationError("Goal weightage must be positive.", code="INVALID_GOAL_WEIGHTAGE")
        checked = validate_rating_in_scale(rating, rating_scale_max)
        total_weight += weight
        weighted_sum += weight * checked

    if total_weight <= ZERO:
        return None
    return (weighted_sum / total_weight).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def resolve_rating_band(
    score: Decimal,
    rating_bands: list[dict[str, Any]] | None = None,
    rating_scale_max: int = 5,
) -> str:
    """Map a calibrated Decimal score to its configured performance band code."""
    checked = validate_rating_in_scale(score, rating_scale_max)
    bands = rating_bands if rating_bands else default_rating_bands(rating_scale_max)
    for band in bands:
        low = Decimal(str(band["min"]))
        high = Decimal(str(band["max"]))
        if low <= checked <= high:
            return str(band["code"])
    return "meets_expectations"


def compute_increment_ctc(
    current_annual_ctc: Decimal,
    *,
    increment_pct: Decimal | None = None,
    proposed_annual_ctc: Decimal | None = None,
) -> tuple[Decimal, Decimal]:
    """Deterministically resolve (increment_pct, proposed_annual_ctc) in 2-decimal INR."""
    if current_annual_ctc <= ZERO:
        raise ValidationError(
            "current_annual_ctc must be greater than zero to compute an increment.",
            code="INVALID_CURRENT_CTC",
        )
    if increment_pct is None and proposed_annual_ctc is None:
        raise ValidationError(
            "Provide either increment_pct or proposed_annual_ctc.",
            code="INCREMENT_INPUT_REQUIRED",
        )

    if proposed_annual_ctc is not None:
        prop = proposed_annual_ctc.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        if prop < current_annual_ctc:
            raise ConflictError(
                "proposed_annual_ctc cannot be lower than current_annual_ctc in a merit increment.",
                code="PROPOSED_CTC_BELOW_CURRENT",
            )
        derived_pct = (((prop - current_annual_ctc) * HUNDRED) / current_annual_ctc).quantize(
            TWO_PLACES, rounding=ROUND_HALF_UP
        )
        return derived_pct, prop

    assert increment_pct is not None
    if increment_pct < ZERO:
        raise ValidationError(
            "increment_pct cannot be negative.",
            code="NEGATIVE_INCREMENT_PCT",
        )
    pct = increment_pct.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    prop = ((current_annual_ctc * (HUNDRED + pct)) / HUNDRED).quantize(
        TWO_PLACES, rounding=ROUND_HALF_UP
    )
    return pct, prop
