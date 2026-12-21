"""Core Monthly Payroll Run Engine, Mid-Month Segmentation, YTD Validator & 2-Stage Lock.

Covers REQ-PAY-001..004, ST-601..604, BUG-004, BUG-011, and D-023:
- Pay-group daily-rate denominator (`calendar_days` | `fixed_30` | `working_days`)
- Mid-month joining, exit, LOP, LOP reversal, backdated salary revision arrears, loans & F&F
- Mid-month transfer segmentation with combined monthly statutory deduplication
- 3-layer YTD & Form 12B opening-balance validation
- Pre-payroll Blocker vs. Warning checker & MoM reconciliation variance engine
- Sandbox Dry-Run side-effect blocker & 2-Stage Maker-Checker + Owner MFA Lock state machine
"""

from __future__ import annotations

import calendar
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from src.attendance.engine import is_weekly_off
from src.core.exceptions import ConflictError, ForbiddenError, ValidationError
from src.payroll.formula import (
    SalaryComponentSpec,
    evaluate_salary_structure,
    quantize_money,
)
from src.payroll.statutory import (
    RuleRecord,
    calculate_epf,
    calculate_esi,
    calculate_gratuity,
    calculate_lwf,
    calculate_monthly_tds,
    calculate_pt,
    resolve_effective_rule,
)

ZERO = Decimal("0.00")
TWO_PLACES = Decimal("0.01")


def indian_financial_year_info(pay_year: int, pay_month: int) -> tuple[str, int]:
    """Return Indian FY label (e.g. '2026-27') and remaining future months in FY (0..11)."""
    if not 1 <= pay_month <= 12:
        raise ValidationError("pay_month must be between 1 and 12.")
    if pay_month >= 4:
        fy_start = pay_year
        fy_end_short = str(pay_year + 1)[-2:]
        remaining_future = 12 - (pay_month - 3)
    else:
        fy_start = pay_year - 1
        fy_end_short = str(pay_year)[-2:]
        remaining_future = 3 - pay_month
    return f"{fy_start}-{fy_end_short}", remaining_future


def compute_denominator_days(
    *,
    pay_year: int,
    pay_month: int,
    day_calc_basis: str,
    holidays: set[date] | None = None,
    weekly_off_config: dict[str, Any] | None = None,
) -> Decimal:
    """Compute pay-group daily-rate denominator (calendar_days | fixed_30 | working_days) (BUG-011)."""
    cal_days = calendar.monthrange(pay_year, pay_month)[1]
    basis = day_calc_basis.strip().lower()
    if basis == "calendar_days":
        return Decimal(str(cal_days)).quantize(TWO_PLACES)
    if basis == "fixed_30":
        return Decimal("30.00")
    if basis == "working_days":
        hols = holidays or set()
        wo_cfg = weekly_off_config or {"days": ["SUN"]}
        working = 0
        for day_num in range(1, cal_days + 1):
            d = date(pay_year, pay_month, day_num)
            if d not in hols and not is_weekly_off(d, wo_cfg):
                working += 1
        return Decimal(str(max(1, working))).quantize(TWO_PLACES)
    raise ValidationError(f"Unsupported day_calc_basis '{day_calc_basis}'.")


def compute_payable_and_lop_days(
    *,
    period_start: date,
    period_end: date,
    segment_start: date,
    segment_end: date,
    doj: date,
    lwd: date | None,
    day_calc_basis: str,
    denominator_days: Decimal,
    attendance_lop_days: Decimal,
    lop_reversal_days: Decimal = ZERO,
    holidays: set[date] | None = None,
    weekly_off_config: dict[str, Any] | None = None,
) -> tuple[Decimal, Decimal]:
    """Compute (paid_days, effective_lop_days) accounting for DOJ/LWD pro-rata, LOP & reversals."""
    eff_start = max(segment_start, doj)
    eff_end = min(segment_end, lwd) if lwd is not None else segment_end
    if eff_end < eff_start:
        return ZERO, denominator_days

    basis = day_calc_basis.strip().lower()
    hols = holidays or set()
    wo_cfg = weekly_off_config or {"days": ["SUN"]}

    total_cal_days = Decimal(str((period_end - period_start).days + 1))
    if basis == "working_days":
        active_days = 0
        cur = eff_start
        while cur <= eff_end:
            if cur not in hols and not is_weekly_off(cur, wo_cfg):
                active_days += 1
            cur += timedelta(days=1)
        eligible_days = Decimal(str(active_days)).quantize(TWO_PLACES)
    elif basis == "fixed_30":
        active_cal = Decimal(str((eff_end - eff_start).days + 1))
        if active_cal >= total_cal_days:
            eligible_days = Decimal("30.00")
        else:
            eligible_days = ((Decimal("30.00") * active_cal) / total_cal_days).quantize(
                TWO_PLACES, rounding=ROUND_HALF_UP
            )
    else:
        eligible_days = Decimal(str((eff_end - eff_start).days + 1)).quantize(TWO_PLACES)

    net_lop = max(ZERO, attendance_lop_days - max(ZERO, lop_reversal_days))
    paid = max(ZERO, min(denominator_days, eligible_days - net_lop))
    effective_lop = max(ZERO, eligible_days - paid)
    return paid.quantize(TWO_PLACES), effective_lop.quantize(TWO_PLACES)


def compute_backdated_arrears(
    *,
    old_monthly_gross: Decimal,
    new_monthly_gross: Decimal,
    revision_effective_from: date,
    current_period_start: date,
) -> Decimal:
    """Compute retrospective salary revision arrears across prior finalized calendar days."""
    if revision_effective_from >= current_period_start or new_monthly_gross <= old_monthly_gross:
        return ZERO

    delta_monthly = new_monthly_gross - old_monthly_gross
    total_arrear = ZERO
    cursor = revision_effective_from
    while cursor < current_period_start:
        month_days = calendar.monthrange(cursor.year, cursor.month)[1]
        month_end = date(cursor.year, cursor.month, month_days)
        seg_end = min(month_end, current_period_start - timedelta(days=1))
        days_covered = Decimal(str((seg_end - cursor).days + 1))
        total_arrear += quantize_money((delta_monthly * days_covered) / Decimal(str(month_days)))
        cursor = seg_end + timedelta(days=1)

    return quantize_money(total_arrear)


def validate_ytd_import(
    *,
    financial_year: str,
    months_elapsed: int,
    ytd_gross: Decimal,
    ytd_tds: Decimal,
    ytd_epf: Decimal,
    ytd_esi: Decimal,
    ytd_pt: Decimal,
    prev_emp_income: Decimal,
    prev_emp_tds: Decimal,
) -> list[str]:
    """3-layer validation for Mid-Year YTD & Form 12B opening balances (ST-601)."""
    parts = financial_year.strip().split("-")
    valid_fy = (
        len(parts) == 2
        and parts[0].isdigit()
        and parts[1].isdigit()
        and len(parts[0]) == 4
        and len(parts[1]) == 2
    )
    if not valid_fy:
        raise ValidationError("financial_year must follow 'YYYY-YY' format (e.g. '2026-27').")
    if int(parts[1]) != (int(parts[0]) + 1) % 100:
        raise ValidationError(f"Consecutive year mismatch in financial_year '{financial_year}'.")
    if not 0 <= months_elapsed <= 11:
        raise ValidationError("months_elapsed must be between 0 and 11.")

    amounts = {
        "ytd_gross": ytd_gross,
        "ytd_tds": ytd_tds,
        "ytd_epf": ytd_epf,
        "ytd_esi": ytd_esi,
        "ytd_pt": ytd_pt,
        "prev_emp_income": prev_emp_income,
        "prev_emp_tds": prev_emp_tds,
    }
    for field_name, val in amounts.items():
        if val < ZERO:
            raise ValidationError(f"{field_name} cannot be negative.")

    if ytd_tds > ytd_gross:
        raise ValidationError("ytd_tds cannot exceed ytd_gross.")
    if prev_emp_tds > prev_emp_income:
        raise ValidationError("prev_emp_tds cannot exceed prev_emp_income.")
    if ytd_epf > ytd_gross:
        raise ValidationError("ytd_epf cannot exceed ytd_gross.")

    warnings: list[str] = []
    if ytd_gross > ZERO and ytd_tds > (ytd_gross * Decimal("0.40")):
        warnings.append("HIGH_YTD_TDS_RATIO: YTD TDS exceeds 40% of YTD Gross; verify Form 26AS/AIS.")
    if months_elapsed == 0 and ytd_gross > ZERO:
        warnings.append("ZERO_MONTHS_WITH_YTD: months_elapsed is 0 while ytd_gross > 0.")
    return warnings


@dataclass(frozen=True)
class AdhocLineInput:
    component_code: str
    component_name: str
    category: str  # earning | deduction | reimbursement | bonus | lop_reversal
    amount: Decimal
    is_taxable: bool = True
    lop_reversal_days: Decimal = ZERO


@dataclass(frozen=True)
class FnfSettlementInput:
    """Optional Full & Final settlement parameters for separating employees (REQ-EXT-004)."""

    encashable_leave_days: Decimal = ZERO
    notice_buyout_days: Decimal = ZERO  # positive = paid to employee
    notice_shortfall_days: Decimal = ZERO  # positive = recovered from employee
    completed_service_years: int = 0
    extra_service_months: int = 0


@dataclass(frozen=True)
class SegmentPayrollInput:
    """Single employee pay segment (1 segment normally; 2+ on mid-month branch/pay-group transfer)."""

    segment_start: date
    segment_end: date
    state_code: str
    specs: list[SalaryComponentSpec]
    annual_ctc: Decimal
    monthly_gross: Decimal
    paid_days: Decimal
    lop_days: Decimal
    denominator_days: Decimal
    day_calc_basis: str
    component_overrides: dict[str, Decimal] = field(default_factory=dict)


@dataclass(frozen=True)
class ComputedItemLine:
    component_code: str
    component_name: str
    category: str  # earning | deduction | statutory_ee | statutory_er | reimbursement | arrear | loan_emi
    amount: Decimal
    taxable_amount: Decimal
    is_arrear: bool = False


@dataclass(frozen=True)
class ComputedSegmentOutput:
    segment_start: date
    segment_end: date
    paid_days: Decimal
    lop_days: Decimal
    denominator_days: Decimal
    day_calc_basis: str
    gross_pay: Decimal
    total_deductions: Decimal
    employer_statutory: Decimal
    net_pay: Decimal
    epf_wages: Decimal
    eps_wages: Decimal
    edli_wages: Decimal
    esi_wages: Decimal
    ee_pf: Decimal
    er_eps: Decimal
    er_epf_diff: Decimal
    ee_esi: Decimal
    er_esi: Decimal
    ee_pt: Decimal
    ee_lwf: Decimal
    er_lwf: Decimal
    monthly_tds: Decimal
    lines: list[ComputedItemLine]
    blockers: list[str]
    warnings: list[str]
    snapshot: dict[str, Any]


def compute_segmented_employee_payroll(
    *,
    emp_code: str,
    emp_name: str,
    gender: str | None,
    has_valid_pan: bool,
    has_uan: bool,
    has_esic: bool,
    has_bank_account: bool,
    payout_status: str,
    is_dry_run: bool,
    country_code: str,
    pay_year: int,
    pay_month: int,
    period_start: date,
    period_end: date,
    segments: list[SegmentPayrollInput],
    rules: list[RuleRecord],
    adhoc_inputs: list[AdhocLineInput] | None = None,
    arrear_amount: Decimal = ZERO,
    loan_emi_amount: Decimal = ZERO,
    fnf_input: FnfSettlementInput | None = None,
    tax_regime: str = "new",
    tax_deductions_jsonb: dict[str, Any] | None = None,
    ytd_gross: Decimal = ZERO,
    ytd_tds: Decimal = ZERO,
    prev_emp_income: Decimal = ZERO,
    prev_emp_tds: Decimal = ZERO,
    ytd_signed_off: bool = True,
    voluntary_full_pf_wage: bool = False,
) -> list[ComputedSegmentOutput]:
    """Compute 1..N monthly segments with combined monthly statutory deduplication (REQ-PAY-001)."""
    if not segments:
        raise ValidationError("At least one payroll segment is required.")

    ordered_segs = sorted(segments, key=lambda s: s.segment_start)
    adhocs = adhoc_inputs or []
    _, remaining_future_months = indian_financial_year_info(pay_year, pay_month)

    epf_rule = resolve_effective_rule(
        rules,
        country_code=country_code,
        rule_type="EPF",
        pay_period_start=period_start,
        pay_period_end=period_end,
    )
    esi_rule = resolve_effective_rule(
        rules,
        country_code=country_code,
        rule_type="ESI",
        pay_period_start=period_start,
        pay_period_end=period_end,
    )
    tds_rule = resolve_effective_rule(
        rules,
        country_code=country_code,
        rule_type="TDS",
        pay_period_start=period_start,
        pay_period_end=period_end,
    )
    assert epf_rule is not None and esi_rule is not None and tds_rule is not None

    # Step 1: Evaluate base structure per segment
    seg_evals = [
        evaluate_salary_structure(
            seg.specs,
            annual_ctc=seg.annual_ctc,
            monthly_gross=seg.monthly_gross,
            paid_days=seg.paid_days,
            denominator_days=seg.denominator_days,
            component_overrides=seg.component_overrides,
        )
        for seg in ordered_segs
    ]

    # Step 2: Aggregate combined monthly statutory bases across all segments for deduplication
    combined_pf_wages = sum((ev.pf_wages for ev in seg_evals), ZERO)
    combined_esi_wages = sum((ev.esi_wages for ev in seg_evals), ZERO)
    combined_full_esi_gross = max((seg.monthly_gross for seg in ordered_segs), default=ZERO)
    combined_paid_days = sum((seg.paid_days for seg in ordered_segs), ZERO)
    ref_denom = ordered_segs[-1].denominator_days

    # Extra earnings/deductions land on the final segment of the month
    extra_gross = ZERO
    extra_taxable = ZERO
    extra_deductions = ZERO
    final_extra_lines: list[ComputedItemLine] = []

    if arrear_amount > ZERO:
        arr = quantize_money(arrear_amount)
        extra_gross += arr
        extra_taxable += arr
        combined_pf_wages += quantize_money(arr * Decimal("0.50"))
        final_extra_lines.append(
            ComputedItemLine("ARREARS", "Salary Revision Arrears", "arrear", arr, arr, is_arrear=True)
        )

    for ad in adhocs:
        amt = quantize_money(ad.amount)
        if amt <= ZERO:
            continue
        if ad.category in {"earning", "bonus"}:
            extra_gross += amt
            tax_amt = amt if ad.is_taxable else ZERO
            extra_taxable += tax_amt
            if ad.category == "earning":
                combined_esi_wages += amt
            final_extra_lines.append(
                ComputedItemLine(ad.component_code, ad.component_name, "earning", amt, tax_amt)
            )
        elif ad.category == "reimbursement":
            extra_gross += amt
            tax_amt = amt if ad.is_taxable else ZERO
            extra_taxable += tax_amt
            final_extra_lines.append(
                ComputedItemLine(ad.component_code, ad.component_name, "reimbursement", amt, tax_amt)
            )
        elif ad.category == "deduction":
            extra_deductions += amt
            final_extra_lines.append(
                ComputedItemLine(ad.component_code, ad.component_name, "deduction", amt, ZERO)
            )

    last_seg = ordered_segs[-1]
    last_eval = seg_evals[-1]
    basic_full = next(
        (ln.full_monthly_amount for ln in last_eval.lines if ln.code == "BASIC"),
        quantize_money(last_seg.monthly_gross * Decimal("0.50")),
    )

    if fnf_input is not None:
        daily_basic = quantize_money(basic_full / last_seg.denominator_days)
        daily_gross = quantize_money(last_seg.monthly_gross / last_seg.denominator_days)
        if fnf_input.encashable_leave_days > ZERO:
            encash_amt = quantize_money(daily_basic * fnf_input.encashable_leave_days)
            extra_gross += encash_amt
            extra_taxable += encash_amt
            final_extra_lines.append(
                ComputedItemLine("LEAVE_ENCASH", "Leave Encashment (F&F)", "earning", encash_amt, encash_amt)
            )
        if fnf_input.notice_buyout_days > ZERO:
            buyout_amt = quantize_money(daily_gross * fnf_input.notice_buyout_days)
            extra_gross += buyout_amt
            extra_taxable += buyout_amt
            final_extra_lines.append(
                ComputedItemLine("NOTICE_BUYOUT", "Notice Period Pay", "earning", buyout_amt, buyout_amt)
            )
        if fnf_input.notice_shortfall_days > ZERO:
            recovery_amt = quantize_money(daily_gross * fnf_input.notice_shortfall_days)
            extra_deductions += recovery_amt
            final_extra_lines.append(
                ComputedItemLine("NOTICE_RECOVERY", "Notice Shortfall Recovery", "deduction", recovery_amt, ZERO)
            )
        grat_rule = resolve_effective_rule(
            rules,
            country_code=country_code,
            rule_type="GRATUITY",
            pay_period_start=period_start,
            pay_period_end=period_end,
            required=False,
        )
        if grat_rule is not None:
            grat = calculate_gratuity(
                basic_full,
                completed_years=fnf_input.completed_service_years,
                extra_months=fnf_input.extra_service_months,
                rules_jsonb=grat_rule.rules_jsonb,
            )
            if grat.eligible and grat.total_gratuity > ZERO:
                extra_gross += grat.total_gratuity
                extra_taxable += grat.taxable_gratuity
                final_extra_lines.append(
                    ComputedItemLine(
                        "GRATUITY",
                        "Gratuity Settlement (F&F)",
                        "earning",
                        grat.total_gratuity,
                        grat.taxable_gratuity,
                    )
                )

    if loan_emi_amount > ZERO:
        emi = quantize_money(loan_emi_amount)
        extra_deductions += emi
        final_extra_lines.append(
            ComputedItemLine("LOAN_EMI", "Loan / Advance EMI Recovery", "loan_emi", emi, ZERO)
        )

    # Combined monthly statutory totals (deduplicated across transfer segments)
    combined_epf = calculate_epf(
        combined_pf_wages,
        rules_jsonb=epf_rule.rules_jsonb,
        voluntary_full_pf_wage=voluntary_full_pf_wage,
        paid_days=min(ref_denom, combined_paid_days),
        denominator_days=ref_denom,
    )
    combined_esi = calculate_esi(
        combined_esi_wages,
        full_month_esi_gross=combined_full_esi_gross,
        rules_jsonb=esi_rule.rules_jsonb,
    )

    final_state = last_seg.state_code
    pt_rule = resolve_effective_rule(
        rules,
        country_code=country_code,
        rule_type="PT",
        state_code=final_state,
        pay_period_start=period_start,
        pay_period_end=period_end,
        required=False,
    )
    combined_pt_wages = sum((ev.pt_wages for ev in seg_evals), ZERO) + extra_gross
    combined_pt = (
        calculate_pt(
            combined_pt_wages,
            pay_month=pay_month,
            gender=gender,
            rules_jsonb=pt_rule.rules_jsonb,
        )
        if pt_rule is not None
        else ZERO
    )

    lwf_rule = resolve_effective_rule(
        rules,
        country_code=country_code,
        rule_type="LWF",
        state_code=final_state,
        pay_period_start=period_start,
        pay_period_end=period_end,
        required=False,
    )
    combined_gross_all = sum((ev.gross_pay for ev in seg_evals), ZERO) + extra_gross
    combined_lwf = (
        calculate_lwf(combined_gross_all, pay_month=pay_month, rules_jsonb=lwf_rule.rules_jsonb)
        if lwf_rule is not None
        else None
    )
    total_ee_lwf = combined_lwf.ee_lwf if combined_lwf is not None else ZERO
    total_er_lwf = combined_lwf.er_lwf if combined_lwf is not None else ZERO

    combined_taxable_month = sum((ev.taxable_earnings for ev in seg_evals), ZERO) + extra_taxable
    projected_future_monthly = last_seg.monthly_gross if fnf_input is None else ZERO
    rem_future = remaining_future_months if fnf_input is None else 0

    tds_res = calculate_monthly_tds(
        regime=tax_regime,
        ytd_taxable_gross=ytd_gross,
        prev_employer_income=prev_emp_income,
        current_month_taxable_gross=combined_taxable_month,
        projected_monthly_taxable_gross=projected_future_monthly,
        remaining_future_months=rem_future,
        ytd_tds_deducted=ytd_tds,
        prev_employer_tds=prev_emp_tds,
        annual_pt_deduction=combined_pt * Decimal("12"),
        deductions_jsonb=tax_deductions_jsonb or {},
        has_valid_pan=has_valid_pan,
        rules_jsonb=tds_rule.rules_jsonb,
    )

    # Allocate statutory across segments so SUM(segments) == combined statutory (zero double charge!)
    outputs: list[ComputedSegmentOutput] = []
    used_ee_pf = ZERO
    used_er_eps = ZERO
    used_er_diff = ZERO
    used_ee_esi = ZERO
    used_er_esi = ZERO
    num_segs = len(ordered_segs)

    for idx, (seg, ev) in enumerate(zip(ordered_segs, seg_evals, strict=True)):
        is_last = idx == (num_segs - 1)
        seg_lines: list[ComputedItemLine] = [
            ComputedItemLine(ln.code, ln.name, ln.category, ln.amount, ln.taxable_amount)
            for ln in ev.lines
        ]

        seg_gross = ev.gross_pay + (extra_gross if is_last else ZERO)
        seg_ded = ev.structure_deductions + (extra_deductions if is_last else ZERO)
        if is_last:
            seg_lines.extend(final_extra_lines)

        if is_last:
            seg_ee_pf = max(ZERO, combined_epf.ee_pf - used_ee_pf)
            seg_er_eps = max(ZERO, combined_epf.er_eps - used_er_eps)
            seg_er_diff = max(ZERO, combined_epf.er_epf_diff - used_er_diff)
            seg_ee_esi = max(ZERO, combined_esi.ee_esi - used_ee_esi)
            seg_er_esi = max(ZERO, combined_esi.er_esi - used_er_esi)
            seg_pt = combined_pt
            seg_ee_lwf = total_ee_lwf
            seg_er_lwf = total_er_lwf
            seg_tds = tds_res.monthly_tds
            seg_er_edli_admin = combined_epf.er_edli + combined_epf.er_admin
        else:
            share = (ev.pf_wages / combined_pf_wages) if combined_pf_wages > ZERO else ZERO
            seg_ee_pf = quantize_money(combined_epf.ee_pf * share)
            seg_er_eps = quantize_money(combined_epf.er_eps * share)
            seg_er_diff = quantize_money(combined_epf.er_epf_diff * share)
            used_ee_pf += seg_ee_pf
            used_er_eps += seg_er_eps
            used_er_diff += seg_er_diff

            esi_share = (ev.esi_wages / combined_esi_wages) if combined_esi_wages > ZERO else ZERO
            seg_ee_esi = quantize_money(combined_esi.ee_esi * esi_share)
            seg_er_esi = quantize_money(combined_esi.er_esi * esi_share)
            used_ee_esi += seg_ee_esi
            used_er_esi += seg_er_esi

            seg_pt = ZERO
            seg_ee_lwf = ZERO
            seg_er_lwf = ZERO
            seg_tds = ZERO
            seg_er_edli_admin = ZERO

        if seg_ee_pf > ZERO:
            seg_lines.append(
                ComputedItemLine("EPF_EE", "Provident Fund (Employee)", "statutory_ee", seg_ee_pf, ZERO)
            )
        if seg_er_eps > ZERO:
            seg_lines.append(
                ComputedItemLine("EPS_ER", "EPS Pension (Employer)", "statutory_er", seg_er_eps, ZERO)
            )
        if seg_er_diff > ZERO:
            seg_lines.append(
                ComputedItemLine("EPF_ER", "EPF Residual (Employer)", "statutory_er", seg_er_diff, ZERO)
            )
        if seg_ee_esi > ZERO:
            seg_lines.append(ComputedItemLine("ESI_EE", "ESI (Employee)", "statutory_ee", seg_ee_esi, ZERO))
        if seg_er_esi > ZERO:
            seg_lines.append(ComputedItemLine("ESI_ER", "ESI (Employer)", "statutory_er", seg_er_esi, ZERO))
        if seg_pt > ZERO:
            seg_lines.append(
                ComputedItemLine("PT", f"Professional Tax ({final_state})", "statutory_ee", seg_pt, ZERO)
            )
        if seg_ee_lwf > ZERO:
            seg_lines.append(
                ComputedItemLine("LWF_EE", f"LWF Employee ({final_state})", "statutory_ee", seg_ee_lwf, ZERO)
            )
        if seg_er_lwf > ZERO:
            seg_lines.append(
                ComputedItemLine("LWF_ER", f"LWF Employer ({final_state})", "statutory_er", seg_er_lwf, ZERO)
            )
        if seg_tds > ZERO:
            tds_label = f"Income Tax / TDS ({tax_regime.upper()})"
            seg_lines.append(ComputedItemLine("TDS", tds_label, "statutory_ee", seg_tds, ZERO))

        stat_ee_total = seg_ee_pf + seg_ee_esi + seg_pt + seg_ee_lwf + seg_tds
        total_ded = seg_ded + stat_ee_total
        er_stat_total = seg_er_eps + seg_er_diff + seg_er_edli_admin + seg_er_esi + seg_er_lwf
        net_pay = seg_gross - total_ded

        blockers: list[str] = []
        warnings: list[str] = []
        if net_pay < ZERO:
            blockers.append(f"NEGATIVE_NET_PAY:{emp_code}")
        if payout_status == "ready" and not has_bank_account and net_pay > ZERO:
            blockers.append(f"MISSING_BANK_IFSC:{emp_code}")
        if not ytd_signed_off:
            blockers.append(f"UNSIGNED_YTD_OPENING_BALANCE:{emp_code}")

        if is_last:
            if tds_res.higher_no_pan_applied or (not has_valid_pan and seg_gross > ZERO):
                warnings.append(f"MISSING_PAN_HIGHER_TDS:{emp_code}")
            if combined_epf.ee_pf > ZERO and not has_uan:
                warnings.append(f"MISSING_UAN:{emp_code}")
            if combined_esi.ee_esi > ZERO and not has_esic:
                warnings.append(f"MISSING_ESIC:{emp_code}")
            if arrear_amount > ZERO:
                warnings.append(f"BACKDATED_ARREARS_INCLUDED:{emp_code}")

        seg_ratio = (ev.pf_wages / combined_pf_wages) if combined_pf_wages > ZERO else Decimal("1")
        snapshot: dict[str, Any] = {
            "watermark": "SANDBOX DRY-RUN — NOT FOR DISBURSEMENT" if is_dry_run else None,
            "emp_code": emp_code,
            "emp_name": emp_name,
            "pay_year": pay_year,
            "pay_month": pay_month,
            "segment_start": seg.segment_start.isoformat(),
            "segment_end": seg.segment_end.isoformat(),
            "state_code": seg.state_code,
            "paid_days": str(seg.paid_days),
            "lop_days": str(seg.lop_days),
            "denominator_days": str(seg.denominator_days),
            "gross_pay": str(seg_gross),
            "total_deductions": str(total_ded),
            "employer_statutory": str(er_stat_total),
            "net_pay": str(net_pay),
            "tax_regime": tax_regime,
            "projected_annual_tax": str(tds_res.total_annual_tax),
            "lines": [
                {
                    "code": ln.component_code,
                    "name": ln.component_name,
                    "category": ln.category,
                    "amount": str(ln.amount),
                    "is_arrear": ln.is_arrear,
                }
                for ln in seg_lines
            ],
        }

        outputs.append(
            ComputedSegmentOutput(
                segment_start=seg.segment_start,
                segment_end=seg.segment_end,
                paid_days=seg.paid_days,
                lop_days=seg.lop_days,
                denominator_days=seg.denominator_days,
                day_calc_basis=seg.day_calc_basis,
                gross_pay=seg_gross,
                total_deductions=total_ded,
                employer_statutory=er_stat_total,
                net_pay=net_pay,
                epf_wages=(
                    combined_epf.epf_wages if is_last else quantize_money(combined_epf.epf_wages * seg_ratio)
                ),
                eps_wages=(
                    combined_epf.eps_wages if is_last else quantize_money(combined_epf.eps_wages * seg_ratio)
                ),
                edli_wages=(
                    combined_epf.edli_wages if is_last else quantize_money(combined_epf.edli_wages * seg_ratio)
                ),
                esi_wages=ev.esi_wages + (extra_gross if is_last and combined_esi.applicable else ZERO),
                ee_pf=seg_ee_pf,
                er_eps=seg_er_eps,
                er_epf_diff=seg_er_diff,
                ee_esi=seg_ee_esi,
                er_esi=seg_er_esi,
                ee_pt=seg_pt,
                ee_lwf=seg_ee_lwf,
                er_lwf=seg_er_lwf,
                monthly_tds=seg_tds,
                lines=seg_lines,
                blockers=blockers,
                warnings=warnings,
                snapshot=snapshot,
            )
        )

    return outputs


@dataclass(frozen=True)
class ReconciliationResult:
    headcount_delta: int
    gross_delta: Decimal
    net_delta: Decimal
    statutory_delta: Decimal
    employee_variances: list[dict[str, Any]]


def compute_mom_reconciliation(
    *,
    current_by_emp: dict[str, tuple[str, Decimal, Decimal, Decimal]],
    previous_by_emp: dict[str, tuple[str, Decimal, Decimal, Decimal]],
    variance_alert_pct: Decimal = Decimal("15.00"),
) -> ReconciliationResult:
    """Compute Month-over-Month headcount, gross, net & >15% employee variance report (BUG-004)."""
    curr_hc = len(current_by_emp)
    prev_hc = len(previous_by_emp)

    curr_gross = sum((v[1] for v in current_by_emp.values()), ZERO)
    prev_gross = sum((v[1] for v in previous_by_emp.values()), ZERO)
    curr_net = sum((v[2] for v in current_by_emp.values()), ZERO)
    prev_net = sum((v[2] for v in previous_by_emp.values()), ZERO)
    curr_stat = sum((v[3] for v in current_by_emp.values()), ZERO)
    prev_stat = sum((v[3] for v in previous_by_emp.values()), ZERO)

    variances: list[dict[str, Any]] = []
    all_codes = sorted(set(current_by_emp.keys()) | set(previous_by_emp.keys()))
    for code in all_codes:
        curr = current_by_emp.get(code)
        prev = previous_by_emp.get(code)
        if curr is not None and prev is None:
            variances.append(
                {
                    "emp_code": code,
                    "emp_name": curr[0],
                    "tag": "NEW_JOINER",
                    "prev_gross": "0.00",
                    "curr_gross": str(curr[1]),
                    "delta_gross": str(curr[1]),
                    "delta_pct": "100.00",
                }
            )
        elif prev is not None and curr is None:
            variances.append(
                {
                    "emp_code": code,
                    "emp_name": prev[0],
                    "tag": "EXITED",
                    "prev_gross": str(prev[1]),
                    "curr_gross": "0.00",
                    "delta_gross": str(-prev[1]),
                    "delta_pct": "-100.00",
                }
            )
        elif curr is not None and prev is not None:
            delta = curr[1] - prev[1]
            if delta == ZERO:
                continue
            pct = (
                quantize_money((abs(delta) * Decimal("100")) / prev[1])
                if prev[1] > ZERO
                else Decimal("100.00")
            )
            tag = "HIGH_VARIANCE" if pct >= variance_alert_pct else "CHANGED"
            variances.append(
                {
                    "emp_code": code,
                    "emp_name": curr[0],
                    "tag": tag,
                    "prev_gross": str(prev[1]),
                    "curr_gross": str(curr[1]),
                    "delta_gross": str(delta),
                    "delta_pct": str(pct),
                }
            )

    return ReconciliationResult(
        headcount_delta=curr_hc - prev_hc,
        gross_delta=curr_gross - prev_gross,
        net_delta=curr_net - prev_net,
        statutory_delta=curr_stat - prev_stat,
        employee_variances=variances,
    )


def validate_payroll_transition(
    *,
    current_status: str,
    target_action: str,
    is_dry_run: bool,
    blockers: list[str],
    maker_membership_id: uuid.UUID | None,
    actor_membership_id: uuid.UUID,
    is_company_owner: bool,
    mfa_verified: bool = False,
    unlock_reason: str | None = None,
) -> str:
    """Enforce 2-Stage Payroll Lock, Maker-Checker separation & Dry-Run side-effect blocker."""
    if current_status == "disbursed_finalized":
        raise ConflictError(
            "Payroll run is Disbursed & Finalized (Stage 2) and is strictly immutable. "
            "Process subsequent adjustments as Arrears or LOP Reversal in the next cycle.",
            code="PAYROLL_FINALIZED_IMMUTABLE",
        )

    if is_dry_run and target_action in {
        "submit_for_approval",
        "approve_stage1",
        "unlock_stage1",
        "finalize_stage2",
        "export_bank_neft",
    }:
        raise ConflictError(
            "Sandbox Dry-Run payroll runs cannot be locked, disbursed, or exported for bank payout.",
            code="DRY_RUN_SIDE_EFFECT_BLOCKED",
        )

    if target_action == "recompute":
        if current_status != "draft":
            raise ConflictError(
                f"Cannot recompute payroll run in status '{current_status}'.",
                code="INVALID_PAYROLL_STATE",
            )
        return "draft"

    if target_action == "submit_for_approval":
        if current_status != "draft":
            raise ConflictError(
                "Only draft payroll runs can be submitted for approval.",
                code="INVALID_PAYROLL_STATE",
            )
        if blockers:
            raise ConflictError(
                f"Resolve pre-payroll blockers before submitting: {', '.join(blockers[:5])}",
                code="PRE_PAYROLL_BLOCKERS_PRESENT",
            )
        return "pending_approval"

    if target_action == "approve_stage1":
        if current_status != "pending_approval":
            raise ConflictError(
                "Payroll run must be in pending_approval to approve.",
                code="INVALID_PAYROLL_STATE",
            )
        if blockers:
            raise ConflictError(
                "Cannot approve payroll run with unresolved blockers.",
                code="PRE_PAYROLL_BLOCKERS_PRESENT",
            )
        if maker_membership_id is not None and maker_membership_id == actor_membership_id and not is_company_owner:
            raise ForbiddenError(
                "Maker-Checker violation: Payroll maker cannot self-approve Stage 1 lock.",
                code="MAKER_CHECKER_CONFLICT",
            )
        return "approved_pre_disbursement"

    if target_action == "unlock_stage1":
        if current_status != "approved_pre_disbursement":
            raise ConflictError(
                "Only Stage 1 (approved_pre_disbursement) runs can be unlocked.",
                code="INVALID_PAYROLL_STATE",
            )
        if not is_company_owner:
            raise ForbiddenError(
                "Only a Company Owner may unlock an Approved (Pre-Disbursement) payroll run.",
                code="OWNER_REQUIRED_FOR_UNLOCK",
            )
        if not mfa_verified:
            raise ForbiddenError(
                "Valid 6-digit TOTP MFA verification is required to unlock Stage 1 payroll.",
                code="MFA_REQUIRED_FOR_UNLOCK",
            )
        if not unlock_reason or len(unlock_reason.strip()) < 10:
            raise ValidationError(
                "A detailed unlock_reason (minimum 10 characters) is required for audit logging."
            )
        return "draft"

    if target_action == "finalize_stage2":
        if current_status != "approved_pre_disbursement":
            raise ConflictError(
                "Payroll run must be Stage 1 Approved (Pre-Disbursement) before Stage 2 Finalization.",
                code="INVALID_PAYROLL_STATE",
            )
        return "disbursed_finalized"

    raise ValidationError(f"Unknown payroll transition action '{target_action}'.")


def deduplicate_employee_ids_preserving_order(
    segment_employee_ids: list[uuid.UUID],
) -> list[uuid.UUID]:
    """BUG-105: Ensure per-employee Stage-2 side effects (loan EMI, arrears) run once across segments."""
    seen: set[uuid.UUID] = set()
    unique: list[uuid.UUID] = []
    for emp_id in segment_employee_ids:
        if emp_id not in seen:
            seen.add(emp_id)
            unique.append(emp_id)
    return unique
