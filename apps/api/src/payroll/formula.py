"""Safe Decimal-only AST Formula Parser & Salary Structure Evaluator (REQ-PAY-001, BUG-011).

Zero eval(), zero float arithmetic, topological dependency resolution with cycle detection,
and deterministic per-component ROUND_HALF_UP to 2 decimals before summing Gross Pay.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from src.core.exceptions import ConflictError, ValidationError

TWO_PLACES = Decimal("0.01")
ZERO = Decimal("0.00")
MAX_FORMULA_LEN = 500
MAX_AST_NODES = 64

_RESERVED_CONTEXT_VARS = frozenset(
    {
        "ANNUAL_CTC",
        "MONTHLY_CTC",
        "MONTHLY_GROSS",
        "PAID_DAYS",
        "DENOMINATOR_DAYS",
    }
)


def quantize_money(value: Decimal) -> Decimal:
    """Deterministic currency rounding to 2 decimal places using ROUND_HALF_UP."""
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class SalaryComponentSpec:
    """Declarative component definition inside salary_structures.components_formula_jsonb."""

    code: str
    name: str
    category: str  # earning | deduction
    formula: str
    is_pf_wage: bool = False
    is_esi_wage: bool = True
    is_pt_wage: bool = True
    is_taxable: bool = True
    prorate_on_lop: bool = True


@dataclass(frozen=True)
class EvaluatedComponentLine:
    """Evaluated full-month and LOP/pro-rata adjusted component output."""

    code: str
    name: str
    category: str
    full_monthly_amount: Decimal
    amount: Decimal
    taxable_amount: Decimal
    is_pf_wage: bool
    is_esi_wage: bool
    is_pt_wage: bool


@dataclass(frozen=True)
class EvaluatedStructureResult:
    """Aggregated salary structure evaluation respecting BUG-011 per-component rounding order."""

    lines: list[EvaluatedComponentLine]
    gross_pay: Decimal
    pf_wages: Decimal
    esi_wages: Decimal
    pt_wages: Decimal
    taxable_earnings: Decimal
    structure_deductions: Decimal


DEFAULT_INDIA_SALARY_COMPONENTS: tuple[dict[str, Any], ...] = (
    {
        "code": "BASIC",
        "name": "Basic Salary",
        "category": "earning",
        "formula": "MONTHLY_GROSS * 0.50",
        "is_pf_wage": True,
        "is_esi_wage": True,
        "is_pt_wage": True,
        "is_taxable": True,
        "prorate_on_lop": True,
    },
    {
        "code": "HRA",
        "name": "House Rent Allowance",
        "category": "earning",
        "formula": "BASIC * 0.40",
        "is_pf_wage": False,
        "is_esi_wage": True,
        "is_pt_wage": True,
        "is_taxable": True,
        "prorate_on_lop": True,
    },
    {
        "code": "SPECIAL_ALLOWANCE",
        "name": "Special Allowance",
        "category": "earning",
        "formula": "max(0, MONTHLY_GROSS - BASIC - HRA)",
        "is_pf_wage": False,
        "is_esi_wage": True,
        "is_pt_wage": True,
        "is_taxable": True,
        "prorate_on_lop": True,
    },
)


def extract_formula_variables(formula: str) -> set[str]:
    """Parse formula AST and return referenced uppercase variable identifiers."""
    tree = _parse_and_validate_ast(formula)
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id not in {"min", "max", "round"}:
            names.add(node.id)
    return names


def _parse_and_validate_ast(formula: str) -> ast.Expression:
    cleaned = formula.strip()
    if not cleaned:
        raise ValidationError("Component formula cannot be empty.")
    if len(cleaned) > MAX_FORMULA_LEN:
        raise ValidationError(f"Component formula exceeds {MAX_FORMULA_LEN} characters.")

    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError as exc:
        raise ValidationError(f"Invalid formula syntax '{cleaned}': {exc.msg}") from exc

    node_count = 0
    for node in ast.walk(tree):
        node_count += 1
        if node_count > MAX_AST_NODES:
            raise ValidationError("Formula complexity exceeds maximum allowed AST nodes.")

        if isinstance(
            node,
            (
                ast.Expression,
                ast.BinOp,
                ast.UnaryOp,
                ast.IfExp,
                ast.Compare,
                ast.BoolOp,
                ast.Load,
                ast.Add,
                ast.Sub,
                ast.Mult,
                ast.Div,
                ast.UAdd,
                ast.USub,
                ast.Eq,
                ast.NotEq,
                ast.Lt,
                ast.LtE,
                ast.Gt,
                ast.GtE,
                ast.And,
                ast.Or,
                ast.Not,
            ),
        ):
            continue

        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise ValidationError("Only numeric literals are allowed in salary formulas.")
            continue

        if isinstance(node, ast.Name):
            if node.id.startswith("_"):
                raise ValidationError(f"Disallowed identifier '{node.id}' in formula.")
            continue

        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in {"min", "max", "round"}:
                raise ValidationError("Only min(), max(), and round() functions are permitted.")
            if node.keywords:
                raise ValidationError("Keyword arguments are not permitted in formula functions.")
            continue

        raise ValidationError(f"Unsupported syntax element '{type(node).__name__}' in formula.")

    return tree


def evaluate_decimal_formula(formula: str, context: dict[str, Decimal]) -> Decimal:
    """Safely evaluate a validated formula strictly using Python Decimal arithmetic."""
    tree = _parse_and_validate_ast(formula)
    result = _eval_node(tree.body, context)
    if not isinstance(result, Decimal):
        raise ValidationError("Formula must evaluate to a numeric Decimal value.")
    return result


def _eval_node(node: ast.AST, context: dict[str, Decimal]) -> Decimal | bool:
    if isinstance(node, ast.Constant):
        return Decimal(str(node.value))

    if isinstance(node, ast.Name):
        if node.id not in context:
            raise ValidationError(f"Unknown variable '{node.id}' in salary formula.")
        return context[node.id]

    if isinstance(node, ast.UnaryOp):
        operand = _eval_node(node.op if False else node.operand, context)
        if isinstance(node.op, ast.Not):
            return not bool(operand)
        if not isinstance(operand, Decimal):
            raise ValidationError("Unary numeric operator requires a Decimal operand.")
        if isinstance(node.op, ast.UAdd):
            return +operand
        if isinstance(node.op, ast.USub):
            return -operand

    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left, context)
        right = _eval_node(node.right, context)
        if not isinstance(left, Decimal) or not isinstance(right, Decimal):
            raise ValidationError("Arithmetic operators require numeric operands.")
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            if right == ZERO:
                raise ConflictError("Division by zero in salary formula.", code="FORMULA_DIV_BY_ZERO")
            return left / right

    if isinstance(node, ast.BoolOp):
        values = [bool(_eval_node(v, context)) for v in node.values]
        if isinstance(node.op, ast.And):
            return all(values)
        if isinstance(node.op, ast.Or):
            return any(values)

    if isinstance(node, ast.Compare):
        left_val = _eval_node(node.left, context)
        for op, comparator in zip(node.ops, node.comparators, strict=True):
            right_val = _eval_node(comparator, context)
            if not isinstance(left_val, Decimal) or not isinstance(right_val, Decimal):
                raise ValidationError("Comparisons require numeric operands.")
            ok = (
                (isinstance(op, ast.Lt) and left_val < right_val)
                or (isinstance(op, ast.LtE) and left_val <= right_val)
                or (isinstance(op, ast.Gt) and left_val > right_val)
                or (isinstance(op, ast.GtE) and left_val >= right_val)
                or (isinstance(op, ast.Eq) and left_val == right_val)
                or (isinstance(op, ast.NotEq) and left_val != right_val)
            )
            if not ok:
                return False
            left_val = right_val
        return True

    if isinstance(node, ast.IfExp):
        cond = bool(_eval_node(node.test, context))
        branch = node.body if cond else node.orelse
        return _eval_node(branch, context)

    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fn = node.func.id
        args = [_eval_node(arg, context) for arg in node.args]
        if any(not isinstance(a, Decimal) for a in args):
            raise ValidationError(f"Function '{fn}' requires numeric arguments.")
        dec_args = [a for a in args if isinstance(a, Decimal)]
        if fn == "min":
            if len(dec_args) < 1:
                raise ValidationError("min() requires at least 1 argument.")
            return min(dec_args)
        if fn == "max":
            if len(dec_args) < 1:
                raise ValidationError("max() requires at least 1 argument.")
            return max(dec_args)
        if fn == "round":
            if len(dec_args) == 1:
                return dec_args[0].quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            if len(dec_args) == 2:
                places = int(dec_args[1])
                quantum = Decimal("1").scaleb(-places)
                return dec_args[0].quantize(quantum, rounding=ROUND_HALF_UP)
            raise ValidationError("round() accepts 1 or 2 arguments.")

    raise ValidationError("Unsupported expression node.")


def _topological_sort_components(specs: list[SalaryComponentSpec]) -> list[SalaryComponentSpec]:
    by_code = {s.code: s for s in specs}
    if len(by_code) != len(specs):
        raise ValidationError("Duplicate component codes found in salary structure.")

    deps: dict[str, set[str]] = {}
    for spec in specs:
        refs = extract_formula_variables(spec.formula)
        unknown = refs - set(by_code.keys()) - _RESERVED_CONTEXT_VARS
        if unknown:
            raise ValidationError(
                f"Component '{spec.code}' references undefined variable(s): {', '.join(sorted(unknown))}."
            )
        deps[spec.code] = refs & set(by_code.keys())

    ordered: list[SalaryComponentSpec] = []
    visiting: set[str] = set()
    visited: set[str] = set()

    def _visit(code: str) -> None:
        if code in visited:
            return
        if code in visiting:
            raise ConflictError(
                f"Circular formula dependency detected involving '{code}'.",
                code="CIRCULAR_FORMULA_DEPENDENCY",
            )
        visiting.add(code)
        for dep in deps[code]:
            _visit(dep)
        visiting.remove(code)
        visited.add(code)
        ordered.append(by_code[code])

    for spec in specs:
        _visit(spec.code)
    return ordered


def parse_component_specs(raw_components: list[dict[str, Any]]) -> list[SalaryComponentSpec]:
    """Convert JSONB component dicts into validated SalaryComponentSpec objects."""
    specs: list[SalaryComponentSpec] = []
    for item in raw_components:
        code = str(item.get("code", "")).strip().upper()
        name = str(item.get("name", code)).strip()
        category = str(item.get("category", "earning")).strip().lower()
        formula = str(item.get("formula", "")).strip()
        if not code or category not in {"earning", "deduction"}:
            raise ValidationError(f"Invalid salary component specification for '{code or name}'.")
        specs.append(
            SalaryComponentSpec(
                code=code,
                name=name,
                category=category,
                formula=formula,
                is_pf_wage=bool(item.get("is_pf_wage", code == "BASIC")),
                is_esi_wage=bool(item.get("is_esi_wage", True)),
                is_pt_wage=bool(item.get("is_pt_wage", True)),
                is_taxable=bool(item.get("is_taxable", True)),
                prorate_on_lop=bool(item.get("prorate_on_lop", True)),
            )
        )
    _topological_sort_components(specs)
    return specs


def evaluate_salary_structure(
    specs: list[SalaryComponentSpec],
    *,
    annual_ctc: Decimal,
    monthly_gross: Decimal,
    paid_days: Decimal,
    denominator_days: Decimal,
    component_overrides: dict[str, Decimal] | None = None,
) -> EvaluatedStructureResult:
    """Evaluate salary components in dependency order with deterministic BUG-011 rounding."""
    if denominator_days <= ZERO:
        raise ConflictError("Denominator days must be positive.", code="INVALID_DENOMINATOR_DAYS")
    if paid_days < ZERO or paid_days > denominator_days:
        raise ConflictError("Paid days must be between 0 and denominator days.", code="INVALID_PAID_DAYS")

    ordered = _topological_sort_components(specs)
    overrides = {k.upper(): quantize_money(Decimal(str(v))) for k, v in (component_overrides or {}).items()}

    monthly_ctc = quantize_money(annual_ctc / Decimal("12"))
    ctx: dict[str, Decimal] = {
        "ANNUAL_CTC": quantize_money(annual_ctc),
        "MONTHLY_CTC": monthly_ctc,
        "MONTHLY_GROSS": quantize_money(monthly_gross),
        "PAID_DAYS": paid_days,
        "DENOMINATOR_DAYS": denominator_days,
    }

    evaluated_lines: list[EvaluatedComponentLine] = []
    gross_pay = ZERO
    pf_wages = ZERO
    esi_wages = ZERO
    pt_wages = ZERO
    taxable_earnings = ZERO
    structure_deductions = ZERO

    for spec in ordered:
        if spec.code in overrides:
            full_amt = overrides[spec.code]
        else:
            full_amt = quantize_money(evaluate_decimal_formula(spec.formula, ctx))
        ctx[spec.code] = full_amt

        if paid_days == ZERO:
            prorated_amt = ZERO
        elif spec.prorate_on_lop and paid_days < denominator_days:
            # BUG-011: Per-component ROUND_HALF_UP to 0.01 BEFORE summing Gross Pay
            prorated_amt = quantize_money((full_amt * paid_days) / denominator_days)
        else:
            prorated_amt = full_amt

        taxable_amt = prorated_amt if (spec.category == "earning" and spec.is_taxable) else ZERO
        line = EvaluatedComponentLine(
            code=spec.code,
            name=spec.name,
            category=spec.category,
            full_monthly_amount=full_amt,
            amount=prorated_amt,
            taxable_amount=taxable_amt,
            is_pf_wage=spec.is_pf_wage,
            is_esi_wage=spec.is_esi_wage,
            is_pt_wage=spec.is_pt_wage,
        )
        evaluated_lines.append(line)

        if spec.category == "earning":
            gross_pay += prorated_amt
            if spec.is_pf_wage:
                pf_wages += prorated_amt
            if spec.is_esi_wage:
                esi_wages += prorated_amt
            if spec.is_pt_wage:
                pt_wages += prorated_amt
            if spec.is_taxable:
                taxable_earnings += prorated_amt
        else:
            structure_deductions += prorated_amt

    return EvaluatedStructureResult(
        lines=evaluated_lines,
        gross_pay=gross_pay,
        pf_wages=pf_wages,
        esi_wages=esi_wages,
        pt_wages=pt_wages,
        taxable_earnings=taxable_earnings,
        structure_deductions=structure_deductions,
    )
