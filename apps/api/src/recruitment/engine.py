"""Pure Decimal Recruitment & ATS Engine: Budget Guards, Pipeline Transitions, Scorecards & Tokens."""

from __future__ import annotations

import hashlib
import hmac
import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from src.core.exceptions import ConflictError, ForbiddenError, ValidationError

ZERO = Decimal("0.00")
TWO_PLACES = Decimal("0.01")

DEFAULT_PIPELINE_STAGES: tuple[str, ...] = (
    "applied",
    "screening",
    "interview",
    "selected",
    "offered",
    "hired",
    "rejected",
)


def slugify_job_title(title: str, suffix: str) -> str:
    """Create a URL-safe slug for hosted Careers Page postings."""
    base = re.sub(r"[^a-z0-9]+", "-", title.strip().lower()).strip("-")
    base = base[:90] or "opening"
    return f"{base}-{suffix.strip().lower()}"


def validate_ctc_budget_range(
    budget_min_ctc: Decimal | None,
    budget_max_ctc: Decimal | None,
) -> None:
    """Ensure requisition CTC bounds are non-negative and min <= max."""
    if budget_min_ctc is not None and budget_min_ctc < ZERO:
        raise ValidationError("budget_min_ctc cannot be negative.")
    if budget_max_ctc is not None and budget_max_ctc < ZERO:
        raise ValidationError("budget_max_ctc cannot be negative.")
    if (
        budget_min_ctc is not None
        and budget_max_ctc is not None
        and budget_max_ctc < budget_min_ctc
    ):
        raise ValidationError(
            "budget_max_ctc must be greater than or equal to budget_min_ctc.",
            code="INVALID_BUDGET_RANGE",
        )


def validate_pipeline_stage_transition(
    *,
    current_stage: str,
    target_stage: str,
    allowed_stages: list[str] | None = None,
    rejection_reason: str | None = None,
) -> str:
    """Validate ATS candidate stage transition and mandatory rejection reason."""
    stages = [s.strip().lower() for s in (allowed_stages or list(DEFAULT_PIPELINE_STAGES))]
    curr = current_stage.strip().lower()
    tgt = target_stage.strip().lower()

    if tgt not in stages:
        raise ValidationError(
            f"Stage '{target_stage}' is not configured in this job's pipeline ({', '.join(stages)}).",
            code="INVALID_PIPELINE_STAGE",
        )
    if curr == "hired" and tgt != "hired":
        raise ConflictError(
            "A hired candidate cannot be moved back to an earlier ATS stage.",
            code="CANDIDATE_ALREADY_HIRED",
        )
    if tgt == "rejected" and (not rejection_reason or len(rejection_reason.strip()) < 3):
        raise ValidationError(
            "A rejection_reason (minimum 3 characters) is required when rejecting a candidate.",
            code="REJECTION_REASON_REQUIRED",
        )
    return tgt


def compute_scorecard_summary(
    ratings: list[Decimal],
    competency_maps: list[dict[str, Any]] | None = None,
) -> tuple[Decimal | None, dict[str, Decimal]]:
    """Compute exact 2-decimal ROUND_HALF_UP overall candidate score & per-competency averages."""
    if not ratings:
        return None, {}

    for r in ratings:
        if r < Decimal("1.00") or r > Decimal("5.00"):
            raise ValidationError(
                f"Interview rating {r} must be between 1.00 and 5.00.",
                code="INVALID_SCORECARD_RATING",
            )

    overall = (sum(ratings, ZERO) / Decimal(str(len(ratings)))).quantize(
        TWO_PLACES, rounding=ROUND_HALF_UP
    )

    comp_totals: dict[str, list[Decimal]] = {}
    for cmap in competency_maps or []:
        for raw_k, raw_v in cmap.items():
            key = str(raw_k).strip().lower()
            if not key or isinstance(raw_v, bool) or raw_v is None:
                continue
            try:
                val = Decimal(str(raw_v))
            except InvalidOperation as exc:
                raise ValidationError(f"Invalid competency score for '{key}'.") from exc
            if val < Decimal("1.00") or val > Decimal("5.00"):
                raise ValidationError(
                    f"Competency '{key}' score {val} must be between 1.00 and 5.00.",
                    code="INVALID_SCORECARD_RATING",
                )
            comp_totals.setdefault(key, []).append(val)

    comp_averages = {
        k: (sum(vals, ZERO) / Decimal(str(len(vals)))).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        for k, vals in sorted(comp_totals.items())
    }
    return overall, comp_averages


def evaluate_offer_budget_guardrail(
    *,
    offered_annual_ctc: Decimal,
    budget_max_ctc: Decimal | None,
    hard_block_over_budget: bool = False,
) -> list[str]:
    """Check offered CTC against approved requisition budget ceiling."""
    if offered_annual_ctc <= ZERO:
        raise ValidationError("offered_annual_ctc must be greater than zero.")
    warnings: list[str] = []
    if budget_max_ctc is not None and offered_annual_ctc > budget_max_ctc:
        excess = (offered_annual_ctc - budget_max_ctc).quantize(TWO_PLACES)
        msg = f"OFFER_EXCEEDS_REQUISITION_BUDGET:excess_inr={excess}"
        if hard_block_over_budget:
            raise ConflictError(
                f"Offered CTC ({offered_annual_ctc}) exceeds approved requisition budget ({budget_max_ctc}).",
                code="OFFER_OVER_BUDGET",
            )
        warnings.append(msg)
    return warnings


def verify_offer_portal_token(
    *,
    raw_token: str,
    expected_token_hash: str,
    offer_expires_at: datetime,
    status: str,
    now: datetime,
) -> None:
    """Constant-time SHA-256 verification of candidate Offer acceptance link & expiry."""
    if status != "sent":
        raise ConflictError(
            f"Offer is already '{status}' and can no longer be accepted or declined.",
            code="OFFER_NOT_OPEN",
        )
    supplied_hash = hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()
    if not hmac.compare_digest(supplied_hash, expected_token_hash):
        raise ForbiddenError(
            "Invalid candidate offer portal token.",
            code="OFFER_TOKEN_INVALID",
        )
    if now >= offer_expires_at:
        raise ForbiddenError(
            "This job offer has expired. Please contact HR for an updated offer.",
            code="OFFER_EXPIRED",
        )
