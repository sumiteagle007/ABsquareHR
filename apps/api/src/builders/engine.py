"""Pure Conditional Workflow Condition Evaluator & Zero-Side-Effect Dry-Run Simulator (ST-204)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any


@dataclass(frozen=True)
class SimulatedStepTrace:
    step_no: int
    approver_role: str
    resolved_role_after_ooo: str
    triggered: bool
    reason: str
    sla_hours: int


@dataclass(frozen=True)
class WorkflowSimulationResult:
    workflow_matched: bool
    active_steps: list[SimulatedStepTrace]
    skipped_steps: list[SimulatedStepTrace]


def _to_decimal_or_none(val: Any) -> Decimal | None:
    if isinstance(val, bool) or val is None:
        return None
    try:
        return Decimal(str(val))
    except InvalidOperation:
        return None


def evaluate_condition_predicate(
    predicate: dict[str, Any] | None,
    sample_context: dict[str, Any],
) -> tuple[bool, str]:
    """Evaluate a single declarative predicate ({field, op, value}) against sample_context."""
    if not predicate or not predicate.get("field"):
        return True, "Always applies (no condition)"

    field_name = str(predicate["field"])
    op = str(predicate.get("op", "eq")).lower()
    expected = predicate.get("value")
    actual = sample_context.get(field_name)

    if actual is None:
        return False, f"Field '{field_name}' not present in payload"

    dec_actual = _to_decimal_or_none(actual)
    dec_expected = _to_decimal_or_none(expected)

    if op in {"gt", "gte", "lt", "lte"}:
        if dec_actual is None or dec_expected is None:
            return False, f"Numeric comparison failed for '{field_name}'"
        ok = (
            (op == "gt" and dec_actual > dec_expected)
            or (op == "gte" and dec_actual >= dec_expected)
            or (op == "lt" and dec_actual < dec_expected)
            or (op == "lte" and dec_actual <= dec_expected)
        )
        return ok, f"{field_name} ({dec_actual}) {op} {dec_expected} -> {ok}"

    if op == "in" and isinstance(expected, list):
        ok = str(actual).lower() in {str(x).lower() for x in expected}
        return ok, f"{field_name} ({actual}) in {expected} -> {ok}"

    if op == "neq":
        ok = str(actual).lower() != str(expected).lower()
        return ok, f"{field_name} ({actual}) != {expected} -> {ok}"

    ok = str(actual).lower() == str(expected).lower()
    return ok, f"{field_name} ({actual}) == {expected} -> {ok}"


def simulate_conditional_workflow(
    *,
    conditions_jsonb: dict[str, Any],
    steps_jsonb: list[dict[str, Any]],
    sample_context: dict[str, Any],
    delegation_rules_jsonb: dict[str, Any] | None = None,
    default_sla_hours: int = 48,
) -> WorkflowSimulationResult:
    """Simulate multi-step conditional workflow with OOO delegation (zero DB writes)."""
    wf_matched, _ = evaluate_condition_predicate(conditions_jsonb, sample_context)
    delegates: dict[str, str] = {
        str(k): str(v) for k, v in (delegation_rules_jsonb or {}).get("ooo_delegates", {}).items()
    }

    active: list[SimulatedStepTrace] = []
    skipped: list[SimulatedStepTrace] = []

    if not wf_matched:
        return WorkflowSimulationResult(workflow_matched=False, active_steps=[], skipped_steps=[])

    for idx, step in enumerate(steps_jsonb, start=1):
        role = str(step.get("approver_role", "reporting_manager"))
        cond = step.get("condition")
        sla = int(step.get("sla_hours", default_sla_hours))
        ok, reason = evaluate_condition_predicate(cond if isinstance(cond, dict) else None, sample_context)
        resolved = delegates.get(role, role)
        if resolved != role:
            reason = f"{reason} (OOO delegated: {role} -> {resolved})"
        trace = SimulatedStepTrace(
            step_no=idx,
            approver_role=role,
            resolved_role_after_ooo=resolved,
            triggered=ok,
            reason=reason,
            sla_hours=sla,
        )
        if ok:
            active.append(trace)
        else:
            skipped.append(trace)

    return WorkflowSimulationResult(workflow_matched=True, active_steps=active, skipped_steps=skipped)
