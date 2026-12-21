"""Effective-Dated India Statutory Compliance Engine (REQ-PAY-005, ST-602, BUG-011).

CRITICAL GOVERNANCE RULE:
- Zero hardcoded statutory rates, slabs, ceilings, or rounding modes exist inside engine
  calculation functions. Every parameter is read exclusively from effective-dated
  `StatutoryRuleVersion.rules_jsonb` published after CA validation.
- `build_seed_india_rule_packs()` provides initial seed templates for DB bootstrapping and
  CA UAT testing; live tenants verify/publish rule versions via Statutory Rule Governance.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal
from typing import Any

from src.core.exceptions import ConflictError, ValidationError

ZERO = Decimal("0.00")
TWO_PLACES = Decimal("0.01")
ONE_RUPEE = Decimal("1")
TEN_RUPEES = Decimal("10")


def apply_statutory_rounding(value: Decimal, mode: str) -> Decimal:
    """Apply jurisdiction-configured statutory rounding encoded inside rules_jsonb."""
    norm = mode.strip().upper()
    if norm == "NEAREST_RUPEE":
        return value.quantize(ONE_RUPEE, rounding=ROUND_HALF_UP).quantize(TWO_PLACES)
    if norm == "CEIL_RUPEE":
        return value.quantize(ONE_RUPEE, rounding=ROUND_CEILING).quantize(TWO_PLACES)
    if norm == "FLOOR_RUPEE":
        return value.quantize(ONE_RUPEE, rounding=ROUND_FLOOR).quantize(TWO_PLACES)
    if norm == "NEAREST_TEN":
        return value.quantize(TEN_RUPEES, rounding=ROUND_HALF_UP).quantize(TWO_PLACES)
    if norm == "TWO_DECIMALS":
        return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    raise ValidationError(f"Unsupported statutory rounding mode: '{mode}'.")


@dataclass(frozen=True)
class RuleRecord:
    """In-memory projection of (StatutoryRulePack + StatutoryRuleVersion) for resolution."""

    country_code: str
    state_code: str | None
    rule_type: str
    version_no: int
    effective_from: date
    effective_to: date | None
    status: str
    rules_jsonb: dict[str, Any]


def resolve_effective_rule(
    rules: list[RuleRecord],
    *,
    country_code: str,
    rule_type: str,
    pay_period_start: date,
    pay_period_end: date,
    state_code: str | None = None,
    required: bool = True,
) -> RuleRecord | None:
    """Resolve published statutory rule version active for the given pay period & state."""
    cc = country_code.upper()
    rt = rule_type.upper()
    sc = state_code.upper() if state_code else None

    matching: list[RuleRecord] = []
    for r in rules:
        if r.status != "published":
            continue
        if r.country_code.upper() != cc or r.rule_type.upper() != rt:
            continue
        r_state = r.state_code.upper() if r.state_code else None
        if sc is not None and r_state != sc:
            continue
        if sc is None and r_state is not None:
            continue
        if r.effective_from <= pay_period_end and (r.effective_to is None or r.effective_to >= pay_period_start):
            matching.append(r)

    if not matching:
        if required:
            loc = f"{cc}/{sc}" if sc else cc
            raise ConflictError(
                f"No published statutory rule pack found for {rt} ({loc}) covering {pay_period_start}.",
                code="MISSING_PUBLISHED_STATUTORY_RULE",
            )
        return None

    matching.sort(key=lambda item: (item.effective_from, item.version_no), reverse=True)
    return matching[0]


# ---------------------------------------------------------------------------
# 1. Employees' Provident Fund (EPF / EPS / EDLI)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class EpfCalculationResult:
    epf_wages: Decimal
    eps_wages: Decimal
    edli_wages: Decimal
    ee_pf: Decimal
    er_eps: Decimal
    er_epf_diff: Decimal
    er_edli: Decimal
    er_admin: Decimal

    @property
    def total_er_contribution(self) -> Decimal:
        return self.er_eps + self.er_epf_diff + self.er_edli + self.er_admin


def calculate_epf(
    pf_wages: Decimal,
    *,
    rules_jsonb: dict[str, Any],
    voluntary_full_pf_wage: bool = False,
    paid_days: Decimal | None = None,
    denominator_days: Decimal | None = None,
    is_eps_eligible: bool = True,
) -> EpfCalculationResult:
    """Compute EE PF, ER EPS, ER EPF residual, EDLI, and Admin charges from rules_jsonb."""
    if pf_wages <= ZERO:
        return EpfCalculationResult(ZERO, ZERO, ZERO, ZERO, ZERO, ZERO, ZERO, ZERO)

    base_ceiling = Decimal(str(rules_jsonb["wage_ceiling"]))
    eps_base_ceiling = Decimal(str(rules_jsonb["eps_wage_ceiling"]))
    edli_base_ceiling = Decimal(str(rules_jsonb.get("edli_wage_ceiling", rules_jsonb["wage_ceiling"])))
    prorate_ceiling = bool(rules_jsonb.get("prorate_ceiling_on_lop", True))

    ratio = Decimal("1")
    if (
        prorate_ceiling
        and paid_days is not None
        and denominator_days is not None
        and denominator_days > ZERO
        and paid_days < denominator_days
    ):
        ratio = paid_days / denominator_days

    effective_ceiling = (base_ceiling * ratio).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    effective_eps_ceiling = (eps_base_ceiling * ratio).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    effective_edli_ceiling = (edli_base_ceiling * ratio).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    ee_rounding = str(rules_jsonb.get("ee_rounding", "NEAREST_RUPEE"))
    er_rounding = str(rules_jsonb.get("er_rounding", "NEAREST_RUPEE"))

    epf_wage = pf_wages if voluntary_full_pf_wage else min(pf_wages, effective_ceiling)
    epf_wage_rounded = apply_statutory_rounding(epf_wage, ee_rounding)
    eps_cap_rounded = apply_statutory_rounding(effective_eps_ceiling, er_rounding)
    eps_wage = min(epf_wage_rounded, eps_cap_rounded) if is_eps_eligible else ZERO
    edli_wage = min(epf_wage_rounded, apply_statutory_rounding(effective_edli_ceiling, er_rounding))

    ee_rate = Decimal(str(rules_jsonb["ee_rate"]))
    er_total_rate = Decimal(str(rules_jsonb["er_total_rate"]))
    er_eps_rate = Decimal(str(rules_jsonb["er_eps_rate"]))
    edli_rate = Decimal(str(rules_jsonb.get("edli_rate", "0")))
    admin_rate = Decimal(str(rules_jsonb.get("admin_rate", "0")))
    min_admin = Decimal(str(rules_jsonb.get("min_admin_charge", "0")))

    ee_pf = apply_statutory_rounding(epf_wage_rounded * ee_rate, ee_rounding)
    er_total_pf = apply_statutory_rounding(epf_wage_rounded * er_total_rate, er_rounding)
    er_eps = apply_statutory_rounding(eps_wage * er_eps_rate, er_rounding) if is_eps_eligible else ZERO
    er_epf_diff = max(ZERO, er_total_pf - er_eps)

    er_edli = apply_statutory_rounding(edli_wage * edli_rate, er_rounding)
    raw_admin = apply_statutory_rounding(epf_wage_rounded * admin_rate, er_rounding)
    er_admin = max(min_admin, raw_admin) if epf_wage_rounded > ZERO else ZERO

    return EpfCalculationResult(
        epf_wages=epf_wage_rounded,
        eps_wages=eps_wage,
        edli_wages=edli_wage,
        ee_pf=ee_pf,
        er_eps=er_eps,
        er_epf_diff=er_epf_diff,
        er_edli=er_edli,
        er_admin=er_admin,
    )


# ---------------------------------------------------------------------------
# 2. Employees' State Insurance (ESI)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class EsiCalculationResult:
    applicable: bool
    esi_wages: Decimal
    ee_esi: Decimal
    er_esi: Decimal


def calculate_esi(
    esi_wages: Decimal,
    *,
    full_month_esi_gross: Decimal,
    rules_jsonb: dict[str, Any],
    active_in_contribution_period: bool = False,
) -> EsiCalculationResult:
    """Compute EE & ER ESI contributions using rules_jsonb ceiling & rounding (e.g. CEIL_RUPEE)."""
    if esi_wages <= ZERO:
        return EsiCalculationResult(False, ZERO, ZERO, ZERO)

    ceiling = Decimal(str(rules_jsonb["wage_ceiling"]))
    applicable = (full_month_esi_gross <= ceiling) or active_in_contribution_period
    if not applicable:
        return EsiCalculationResult(False, ZERO, ZERO, ZERO)

    ee_rate = Decimal(str(rules_jsonb["ee_rate"]))
    er_rate = Decimal(str(rules_jsonb["er_rate"]))
    ee_rounding = str(rules_jsonb.get("ee_rounding", "CEIL_RUPEE"))
    er_rounding = str(rules_jsonb.get("er_rounding", "CEIL_RUPEE"))

    ee_esi = apply_statutory_rounding(esi_wages * ee_rate, ee_rounding)
    er_esi = apply_statutory_rounding(esi_wages * er_rate, er_rounding)
    return EsiCalculationResult(True, esi_wages, ee_esi, er_esi)


# ---------------------------------------------------------------------------
# 3. State-Wise Professional Tax (PT)
# ---------------------------------------------------------------------------
def calculate_pt(
    pt_wages: Decimal,
    *,
    pay_month: int,
    gender: str | None,
    rules_jsonb: dict[str, Any],
) -> Decimal:
    """Evaluate state-keyed PT slab table with gender exemptions & month overrides (e.g. Feb)."""
    if pt_wages <= ZERO:
        return ZERO

    norm_gender = (gender or "").strip().lower()
    rounding_mode = str(rules_jsonb.get("rounding", "NEAREST_RUPEE"))
    slabs: list[dict[str, Any]] = list(rules_jsonb.get("slabs", []))

    for slab in slabs:
        allowed_genders = slab.get("genders")
        if allowed_genders and norm_gender not in {str(g).lower() for g in allowed_genders}:
            continue
        min_w = Decimal(str(slab.get("min_wage", "0")))
        max_raw = slab.get("max_wage")
        max_w = Decimal(str(max_raw)) if max_raw is not None else None

        if pt_wages >= min_w and (max_w is None or pt_wages <= max_w):
            month_overrides: dict[str, Any] = dict(slab.get("month_overrides") or {})
            amt_raw = month_overrides.get(str(pay_month), slab["amount"])
            return apply_statutory_rounding(Decimal(str(amt_raw)), rounding_mode)

    return ZERO


# ---------------------------------------------------------------------------
# 4. State-Wise Labour Welfare Fund (LWF)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class LwfCalculationResult:
    ee_lwf: Decimal
    er_lwf: Decimal


def calculate_lwf(
    gross_wages: Decimal,
    *,
    pay_month: int,
    rules_jsonb: dict[str, Any],
) -> LwfCalculationResult:
    """Evaluate state-keyed LWF contribution in applicable statutory months."""
    applicable_months = {int(m) for m in rules_jsonb.get("applicable_months", [])}
    min_gross = Decimal(str(rules_jsonb.get("min_gross", "0")))
    if gross_wages <= ZERO or gross_wages < min_gross or pay_month not in applicable_months:
        return LwfCalculationResult(ZERO, ZERO)

    rounding = str(rules_jsonb.get("rounding", "NEAREST_RUPEE"))
    ee = apply_statutory_rounding(Decimal(str(rules_jsonb.get("ee_amount", "0"))), rounding)
    er = apply_statutory_rounding(Decimal(str(rules_jsonb.get("er_amount", "0"))), rounding)
    return LwfCalculationResult(ee, er)


# ---------------------------------------------------------------------------
# 5. Income Tax / Monthly TDS (Old & New Regimes, Rebate 87A, Marginal Relief, Surcharge, Cess)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class TdsCalculationResult:
    regime: str
    projected_annual_gross: Decimal
    standard_deduction: Decimal
    chapter_via_and_exemptions: Decimal
    net_taxable_income: Decimal
    annual_slab_tax: Decimal
    rebate_87a: Decimal
    surcharge: Decimal
    cess: Decimal
    total_annual_tax: Decimal
    monthly_tds: Decimal
    higher_no_pan_applied: bool


def _compute_progressive_slab_tax(taxable_income: Decimal, slabs: list[dict[str, Any]]) -> Decimal:
    if taxable_income <= ZERO:
        return ZERO
    tax = ZERO
    prev_limit = ZERO
    for slab in slabs:
        up_to_raw = slab.get("up_to")
        rate = Decimal(str(slab["rate"]))
        if up_to_raw is None:
            tax += (taxable_income - prev_limit) * rate
            break
        up_to = Decimal(str(up_to_raw))
        if taxable_income > up_to:
            tax += (up_to - prev_limit) * rate
            prev_limit = up_to
        else:
            tax += (taxable_income - prev_limit) * rate
            break
    return tax


def calculate_monthly_tds(
    *,
    regime: str,
    ytd_taxable_gross: Decimal,
    prev_employer_income: Decimal,
    current_month_taxable_gross: Decimal,
    projected_monthly_taxable_gross: Decimal,
    remaining_future_months: int,
    ytd_tds_deducted: Decimal,
    prev_employer_tds: Decimal,
    annual_pt_deduction: Decimal,
    deductions_jsonb: dict[str, Any],
    has_valid_pan: bool,
    rules_jsonb: dict[str, Any],
) -> TdsCalculationResult:
    """Compute monthly TDS dynamically from effective-dated regime slabs, 87A rebate & caps."""
    reg_key = regime.strip().lower()
    regimes_cfg: dict[str, Any] = dict(rules_jsonb.get("regimes") or {})
    if reg_key not in regimes_cfg:
        raise ValidationError(f"Unsupported tax regime '{regime}'.")

    rcfg: dict[str, Any] = dict(regimes_cfg[reg_key])
    rem_future = max(0, remaining_future_months)
    rem_including_current = rem_future + 1

    projected_annual_gross = (
        ytd_taxable_gross
        + prev_employer_income
        + current_month_taxable_gross
        + (projected_monthly_taxable_gross * Decimal(str(rem_future)))
    )

    std_ded_cap = Decimal(str(rcfg.get("standard_deduction", "0")))
    standard_deduction = min(projected_annual_gross, std_ded_cap)

    extra_deductions = ZERO
    if bool(rcfg.get("allow_pt_deduction", False)):
        extra_deductions += max(ZERO, annual_pt_deduction)

    deduction_caps: dict[str, Any] = dict(rcfg.get("deduction_caps") or {})
    for section_code, cap_raw in deduction_caps.items():
        claimed_raw = deductions_jsonb.get(section_code, "0")
        claimed = max(ZERO, Decimal(str(claimed_raw)))
        if cap_raw is None:
            extra_deductions += claimed
        else:
            extra_deductions += min(claimed, Decimal(str(cap_raw)))

    raw_taxable = max(ZERO, projected_annual_gross - standard_deduction - extra_deductions)
    income_rounding = str(rules_jsonb.get("taxable_income_rounding", "NEAREST_TEN"))
    net_taxable_income = apply_statutory_rounding(raw_taxable, income_rounding)

    slabs: list[dict[str, Any]] = list(rcfg.get("slabs", []))
    slab_tax = _compute_progressive_slab_tax(net_taxable_income, slabs)

    rebate_limit = Decimal(str(rcfg.get("rebate_87a_income_limit", "0")))
    rebate_max = Decimal(str(rcfg.get("rebate_87a_max_tax", "0")))
    marginal_relief_enabled = bool(rcfg.get("rebate_87a_marginal_relief", False))

    rebate_87a = ZERO
    tax_after_rebate = slab_tax
    if net_taxable_income <= rebate_limit:
        rebate_87a = min(slab_tax, rebate_max)
        tax_after_rebate = max(ZERO, slab_tax - rebate_87a)
    elif marginal_relief_enabled and rebate_limit > ZERO:
        excess_income = net_taxable_income - rebate_limit
        if slab_tax > excess_income:
            rebate_87a = slab_tax - excess_income
            tax_after_rebate = excess_income

    # Surcharge slabs
    surcharge = ZERO
    surcharge_slabs: list[dict[str, Any]] = list(rcfg.get("surcharge_slabs", []))
    for s_slab in surcharge_slabs:
        s_min = Decimal(str(s_slab["above"]))
        s_max_raw = s_slab.get("up_to")
        s_max = Decimal(str(s_max_raw)) if s_max_raw is not None else None
        if net_taxable_income > s_min and (s_max is None or net_taxable_income <= s_max):
            surcharge_rate = Decimal(str(s_slab["rate"]))
            surcharge = tax_after_rebate * surcharge_rate
            break

    cess_rate = Decimal(str(rules_jsonb.get("cess_rate", "0")))
    cess = (tax_after_rebate + surcharge) * cess_rate
    rounding_mode = str(rules_jsonb.get("rounding", "NEAREST_RUPEE"))
    total_annual_tax = apply_statutory_rounding(tax_after_rebate + surcharge + cess, rounding_mode)

    # Section 206AA missing-PAN floor if configured in rules_jsonb
    higher_no_pan_applied = False
    basic_exemption = Decimal(str(rcfg.get("basic_exemption_limit", "0")))
    no_pan_min_rate = Decimal(str(rules_jsonb.get("no_pan_min_rate", "0")))
    if not has_valid_pan and net_taxable_income > basic_exemption and no_pan_min_rate > ZERO:
        no_pan_floor = apply_statutory_rounding(
            (net_taxable_income - basic_exemption) * no_pan_min_rate,
            rounding_mode,
        )
        if no_pan_floor > total_annual_tax:
            total_annual_tax = no_pan_floor
            higher_no_pan_applied = True

    remaining_annual_tax = max(ZERO, total_annual_tax - ytd_tds_deducted - prev_employer_tds)
    monthly_tds = apply_statutory_rounding(
        remaining_annual_tax / Decimal(str(rem_including_current)),
        rounding_mode,
    )

    return TdsCalculationResult(
        regime=reg_key,
        projected_annual_gross=projected_annual_gross.quantize(TWO_PLACES),
        standard_deduction=standard_deduction.quantize(TWO_PLACES),
        chapter_via_and_exemptions=extra_deductions.quantize(TWO_PLACES),
        net_taxable_income=net_taxable_income,
        annual_slab_tax=slab_tax.quantize(TWO_PLACES),
        rebate_87a=rebate_87a.quantize(TWO_PLACES),
        surcharge=surcharge.quantize(TWO_PLACES),
        cess=cess.quantize(TWO_PLACES),
        total_annual_tax=total_annual_tax,
        monthly_tds=monthly_tds,
        higher_no_pan_applied=higher_no_pan_applied,
    )


# ---------------------------------------------------------------------------
# 6. Payment of Gratuity
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class GratuityCalculationResult:
    eligible: bool
    counted_years: int
    total_gratuity: Decimal
    exempt_gratuity: Decimal
    taxable_gratuity: Decimal


def calculate_gratuity(
    last_drawn_wage: Decimal,
    *,
    completed_years: int,
    extra_months: int,
    rules_jsonb: dict[str, Any],
) -> GratuityCalculationResult:
    """Compute F&F gratuity payout & tax-exempt split from rules_jsonb."""
    min_years = int(rules_jsonb["min_service_years"])
    round_months = int(rules_jsonb.get("round_up_after_months", 6))

    counted_years = completed_years + (1 if extra_months > round_months else 0)
    if completed_years < min_years and counted_years < min_years:
        return GratuityCalculationResult(False, counted_years, ZERO, ZERO, ZERO)

    numerator = Decimal(str(rules_jsonb["formula_numerator"]))
    denominator = Decimal(str(rules_jsonb["formula_denominator"]))
    rounding = str(rules_jsonb.get("rounding", "NEAREST_RUPEE"))
    exempt_cap = Decimal(str(rules_jsonb["tax_exempt_ceiling"]))

    raw = (last_drawn_wage * numerator * Decimal(str(counted_years))) / denominator
    total = apply_statutory_rounding(raw, rounding)
    exempt = min(total, exempt_cap)
    taxable = max(ZERO, total - exempt)
    return GratuityCalculationResult(True, counted_years, total, exempt, taxable)


# ---------------------------------------------------------------------------
# 7. Seedable Rule Pack Catalog (CA Sign-Off Required Before Production Publish)
# ---------------------------------------------------------------------------
def build_seed_india_rule_packs(effective_from: date = date(2025, 4, 1)) -> list[RuleRecord]:
    """Return baseline India statutory rule packs for DB seeding & CA Golden Test Pack UAT."""
    return [
        RuleRecord(
            country_code="IN",
            state_code=None,
            rule_type="EPF",
            version_no=1,
            effective_from=effective_from,
            effective_to=None,
            status="published",
            rules_jsonb={
                "wage_ceiling": "15000.00",
                "eps_wage_ceiling": "15000.00",
                "edli_wage_ceiling": "15000.00",
                "prorate_ceiling_on_lop": True,
                "ee_rate": "0.12",
                "er_total_rate": "0.12",
                "er_eps_rate": "0.0833",
                "edli_rate": "0.005",
                "admin_rate": "0.005",
                "min_admin_charge": "500.00",
                "ee_rounding": "NEAREST_RUPEE",
                "er_rounding": "NEAREST_RUPEE",
            },
        ),
        RuleRecord(
            country_code="IN",
            state_code=None,
            rule_type="ESI",
            version_no=1,
            effective_from=effective_from,
            effective_to=None,
            status="published",
            rules_jsonb={
                "wage_ceiling": "21000.00",
                "ee_rate": "0.0075",
                "er_rate": "0.0325",
                "ee_rounding": "CEIL_RUPEE",
                "er_rounding": "CEIL_RUPEE",
            },
        ),
        RuleRecord(
            country_code="IN",
            state_code="MH",
            rule_type="PT",
            version_no=1,
            effective_from=effective_from,
            effective_to=None,
            status="published",
            rules_jsonb={
                "rounding": "NEAREST_RUPEE",
                "slabs": [
                    {"min_wage": "0", "max_wage": "7500", "genders": ["male", "other", ""], "amount": "0"},
                    {
                        "min_wage": "7500.01",
                        "max_wage": "10000",
                        "genders": ["male", "other", ""],
                        "amount": "175",
                    },
                    {"min_wage": "0", "max_wage": "25000", "genders": ["female"], "amount": "0"},
                    {
                        "min_wage": "10000.01",
                        "max_wage": None,
                        "genders": ["male", "other", ""],
                        "amount": "200",
                        "month_overrides": {"2": "300"},
                    },
                    {
                        "min_wage": "25000.01",
                        "max_wage": None,
                        "genders": ["female"],
                        "amount": "200",
                        "month_overrides": {"2": "300"},
                    },
                ],
            },
        ),
        RuleRecord(
            country_code="IN",
            state_code="KA",
            rule_type="PT",
            version_no=1,
            effective_from=effective_from,
            effective_to=None,
            status="published",
            rules_jsonb={
                "rounding": "NEAREST_RUPEE",
                "slabs": [
                    {"min_wage": "0", "max_wage": "24999.99", "amount": "0"},
                    {"min_wage": "25000", "max_wage": None, "amount": "200"},
                ],
            },
        ),
        RuleRecord(
            country_code="IN",
            state_code="TN",
            rule_type="PT",
            version_no=1,
            effective_from=effective_from,
            effective_to=None,
            status="published",
            rules_jsonb={
                "rounding": "NEAREST_RUPEE",
                "slabs": [
                    {"min_wage": "0", "max_wage": "3500", "amount": "0"},
                    {"min_wage": "3500.01", "max_wage": "5000", "amount": "22.50"},
                    {"min_wage": "5000.01", "max_wage": "7500", "amount": "52.50"},
                    {"min_wage": "7500.01", "max_wage": "10000", "amount": "115"},
                    {"min_wage": "10000.01", "max_wage": "12500", "amount": "171"},
                    {"min_wage": "12500.01", "max_wage": None, "amount": "208"},
                ],
            },
        ),
        RuleRecord(
            country_code="IN",
            state_code="MH",
            rule_type="LWF",
            version_no=1,
            effective_from=effective_from,
            effective_to=None,
            status="published",
            rules_jsonb={
                "applicable_months": [6, 12],
                "min_gross": "1.00",
                "ee_amount": "25.00",
                "er_amount": "75.00",
                "rounding": "NEAREST_RUPEE",
            },
        ),
        RuleRecord(
            country_code="IN",
            state_code="KA",
            rule_type="LWF",
            version_no=1,
            effective_from=effective_from,
            effective_to=None,
            status="published",
            rules_jsonb={
                "applicable_months": [12],
                "min_gross": "1.00",
                "ee_amount": "20.00",
                "er_amount": "40.00",
                "rounding": "NEAREST_RUPEE",
            },
        ),
        RuleRecord(
            country_code="IN",
            state_code=None,
            rule_type="TDS",
            version_no=1,
            effective_from=effective_from,
            effective_to=None,
            status="published",
            rules_jsonb={
                "cess_rate": "0.04",
                "no_pan_min_rate": "0.20",
                "taxable_income_rounding": "NEAREST_TEN",
                "rounding": "NEAREST_RUPEE",
                "regimes": {
                    "new": {
                        "basic_exemption_limit": "400000",
                        "standard_deduction": "75000",
                        "allow_pt_deduction": False,
                        "rebate_87a_income_limit": "1200000",
                        "rebate_87a_max_tax": "60000",
                        "rebate_87a_marginal_relief": True,
                        "deduction_caps": {},
                        "slabs": [
                            {"up_to": "400000", "rate": "0.00"},
                            {"up_to": "800000", "rate": "0.05"},
                            {"up_to": "1200000", "rate": "0.10"},
                            {"up_to": "1600000", "rate": "0.15"},
                            {"up_to": "2000000", "rate": "0.20"},
                            {"up_to": "2400000", "rate": "0.25"},
                            {"up_to": None, "rate": "0.30"},
                        ],
                        "surcharge_slabs": [
                            {"above": "5000000", "up_to": "10000000", "rate": "0.10"},
                            {"above": "10000000", "up_to": "20000000", "rate": "0.15"},
                            {"above": "20000000", "up_to": None, "rate": "0.25"},
                        ],
                    },
                    "old": {
                        "basic_exemption_limit": "250000",
                        "standard_deduction": "50000",
                        "allow_pt_deduction": True,
                        "rebate_87a_income_limit": "500000",
                        "rebate_87a_max_tax": "12500",
                        "rebate_87a_marginal_relief": False,
                        "deduction_caps": {
                            "80C": "150000",
                            "80CCD1B": "50000",
                            "80D": "75000",
                            "SEC24B": "200000",
                            "HRA_EXEMPT": None,
                        },
                        "slabs": [
                            {"up_to": "250000", "rate": "0.00"},
                            {"up_to": "500000", "rate": "0.05"},
                            {"up_to": "1000000", "rate": "0.20"},
                            {"up_to": None, "rate": "0.30"},
                        ],
                        "surcharge_slabs": [
                            {"above": "5000000", "up_to": "10000000", "rate": "0.10"},
                            {"above": "10000000", "up_to": "20000000", "rate": "0.15"},
                            {"above": "20000000", "up_to": "50000000", "rate": "0.25"},
                            {"above": "50000000", "up_to": None, "rate": "0.37"},
                        ],
                    },
                },
            },
        ),
        RuleRecord(
            country_code="IN",
            state_code=None,
            rule_type="GRATUITY",
            version_no=1,
            effective_from=effective_from,
            effective_to=None,
            status="published",
            rules_jsonb={
                "min_service_years": 5,
                "round_up_after_months": 6,
                "formula_numerator": "15",
                "formula_denominator": "26",
                "tax_exempt_ceiling": "2000000.00",
                "rounding": "NEAREST_RUPEE",
            },
        ),
    ]
