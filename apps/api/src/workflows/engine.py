"""Pure workflow routing guardrails: no self-approval, inactive fallback, and SLA aging."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from src.core.exceptions import ConflictError


def resolve_workflow_step_progression(
    *,
    steps_jsonb: list[dict[str, Any]],
    delegation_rules_jsonb: dict[str, Any] | None,
    current_step: int,
    decision: str,
    default_sla_hours: int = 48,
) -> tuple[str, int, str | None, int]:
    """BUG-108: Compute (next_status, next_step_no, next_approver_role, next_sla_hours)."""
    if decision == "reject":
        return "rejected", current_step, None, default_sla_hours

    if current_step < len(steps_jsonb):
        next_idx = current_step + 1
        step_cfg = steps_jsonb[next_idx - 1]
        raw_role = str(step_cfg.get("approver_role", "hr_head"))
        delegates = {
            str(k): str(v)
            for k, v in (delegation_rules_jsonb or {}).get("ooo_delegates", {}).items()
        }
        resolved_role = delegates.get(raw_role, raw_role)
        sla = int(step_cfg.get("sla_hours", default_sla_hours))
        return "pending", next_idx, resolved_role, sla

    return "approved", current_step, None, default_sla_hours


def resolve_next_approver(
    *,
    requester_membership_id: uuid.UUID,
    candidate_approvers: list[uuid.UUID | None],
    active_membership_ids: set[uuid.UUID],
    hr_fallback_membership_id: uuid.UUID | None,
) -> uuid.UUID:
    """Resolve an active, non-self approver with fallback to HR Head/Owner (BUG-006)."""
    for candidate in candidate_approvers:
        if candidate is None:
            continue
        if candidate == requester_membership_id:
            continue
        if candidate not in active_membership_ids:
            continue
        return candidate

    if (
        hr_fallback_membership_id is not None
        and hr_fallback_membership_id != requester_membership_id
        and hr_fallback_membership_id in active_membership_ids
    ):
        return hr_fallback_membership_id

    raise ConflictError(
        "No eligible active approver found without self-approval conflict.",
        code="NO_ELIGIBLE_APPROVER",
    )


def compute_sla_aging(
    sla_due_at: datetime,
    now: datetime,
) -> tuple[Literal["critical", "high", "medium"], bool, str]:
    """Compute inbox priority, overdue flag, and human-readable aging label."""
    delta_hours = (sla_due_at - now).total_seconds() / 3600.0
    if delta_hours < 0:
        overdue_hours = abs(delta_hours)
        if overdue_hours >= 24:
            days = int(overdue_hours // 24)
            return "critical", True, f"{days}d overdue"
        return "critical", True, f"{max(1, int(overdue_hours))}h overdue"

    if delta_hours <= 12:
        return "high", False, f"Due in {max(1, int(delta_hours))}h"

    days_left = max(1, int(delta_hours // 24))
    return "medium", False, f"Due in {days_left}d"
