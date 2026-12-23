"""Sprint 4 CA Golden Test Pack & Payroll Guardrail Tests (EP-06, ST-601..606, BUG-011, BUG-012)."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest

from src.core.celery_app import CELERY_QUEUE_NAMES, celery_app
from src.core.exceptions import ConflictError, ForbiddenError, ValidationError
from src.payroll.engine import (
    FnfSettlementInput,
    SegmentPayrollInput,
    compute_backdated_arrears,
    compute_denominator_days,
    compute_mom_reconciliation,
    compute_payable_and_lop_days,
    compute_segmented_employee_payroll,
    indian_financial_year_info,
    validate_payroll_transition,
    validate_ytd_import,
)
from src.payroll.exports import (
    BankPayoutRow,
    EcrMemberRow,
    build_payslip_pdf_bytes,
    decrypt_payslip_pdf,
    derive_payslip_password,
    encrypt_payslip_pdf,
    generate_bank_neft_csv,
    generate_epf_ecr_txt,
)
from src.payroll.formula import (
    DEFAULT_INDIA_SALARY_COMPONENTS,
    evaluate_decimal_formula,
    evaluate_salary_structure,
    parse_component_specs,
)
from src.payroll.statutory import (
    build_seed_india_rule_packs,
    calculate_epf,
    calculate_esi,
    calculate_gratuity,
    calculate_lwf,
    calculate_monthly_tds,
    calculate_pt,
    resolve_effective_rule,
)
from src.payroll.tasks import PAYSLIP_CHUNK_SIZE, chunk_items


def test_formula_ast_parser_security_cycle_detection_and_bug011_rounding() -> None:
    # Ternary + min/max evaluation purely in Decimal
    res = evaluate_decimal_formula(
        "15000 if BASIC > 15000 else max(5000, BASIC)",
        {"BASIC": Decimal("24000.00")},
    )
    assert res == Decimal("15000")

    # Malicious / unsafe syntax blocked
    for unsafe in (
        "__import__('os').system('whoami')",
        "BASIC.__class__",
        "open('/etc/passwd')",
        "BASIC[0]",
    ):
        with pytest.raises(ValidationError):
            evaluate_decimal_formula(unsafe, {"BASIC": Decimal("10000")})

    # Circular dependency blocked
    with pytest.raises(ConflictError) as exc_cycle:
        parse_component_specs(
            [
                {"code": "BASIC", "name": "Basic", "category": "earning", "formula": "HRA * 2"},
                {"code": "HRA", "name": "HRA", "category": "earning", "formula": "BASIC * 0.4"},
            ]
        )
    assert exc_cycle.value.code == "CIRCULAR_FORMULA_DEPENDENCY"

    # BUG-011: Per-component ROUND_HALF_UP to 0.01 BEFORE summing Gross Pay on non-terminating LOP fraction
    assert all("MONTHLY_GROSS" in str(item["formula"]) or "BASIC" in str(item["formula"]) for item in DEFAULT_INDIA_SALARY_COMPONENTS)
    assert all("GROSS" not in str(item["formula"]).replace("MONTHLY_GROSS", "") for item in DEFAULT_INDIA_SALARY_COMPONENTS)
    specs = parse_component_specs(list(DEFAULT_INDIA_SALARY_COMPONENTS))
    evaluated = evaluate_salary_structure(
        specs,
        annual_ctc=Decimal("600000.00"),
        monthly_gross=Decimal("50000.00"),
        paid_days=Decimal("17.00"),
        denominator_days=Decimal("31.00"),
    )
    earning_sum = sum((ln.amount for ln in evaluated.lines if ln.category == "earning"), Decimal("0.00"))
    assert earning_sum == evaluated.gross_pay
    # Basic: 25000 * 17 / 31 = 13709.6774 -> 13709.68
    # HRA:   10000 * 17 / 31 = 5483.8709  -> 5483.87
    # Spec:  15000 * 17 / 31 = 8225.8064  -> 8225.81
    assert evaluated.lines[0].amount == Decimal("13709.68")
    assert evaluated.lines[1].amount == Decimal("5483.87")
    assert evaluated.lines[2].amount == Decimal("8225.81")
    assert evaluated.gross_pay == Decimal("27419.36")


def test_ca_golden_pack_epf_esi_pt_and_lwf() -> None:
    rules = build_seed_india_rule_packs()
    d_start, d_end = date(2026, 12, 1), date(2026, 12, 31)

    epf_rule = resolve_effective_rule(
        rules, country_code="IN", rule_type="EPF", pay_period_start=d_start, pay_period_end=d_end
    )
    assert epf_rule is not None

    # 1. Capped at ₹15,000 ceiling: EE=1800, EPS=1250, ER_DIFF=550 (1250+550 == 1800)
    epf_capped = calculate_epf(Decimal("25000.00"), rules_jsonb=epf_rule.rules_jsonb)
    assert epf_capped.epf_wages == Decimal("15000.00")
    assert epf_capped.ee_pf == Decimal("1800.00")
    assert epf_capped.er_eps == Decimal("1250.00")
    assert epf_capped.er_epf_diff == Decimal("550.00")

    # 2. Voluntary full PF wage opt-in: EE=12% of 25000=3000, EPS still capped at 1250, ER_DIFF=1750
    epf_vol = calculate_epf(
        Decimal("25000.00"),
        rules_jsonb=epf_rule.rules_jsonb,
        voluntary_full_pf_wage=True,
    )
    assert epf_vol.ee_pf == Decimal("3000.00")
    assert epf_vol.er_eps == Decimal("1250.00")
    assert epf_vol.er_epf_diff == Decimal("1750.00")

    # 3. LOP pro-rated EPF ceiling (15/30 days -> ₹7,500 ceiling -> EE ₹900)
    epf_lop = calculate_epf(
        Decimal("12500.00"),
        rules_jsonb=epf_rule.rules_jsonb,
        paid_days=Decimal("15.00"),
        denominator_days=Decimal("30.00"),
    )
    assert epf_lop.epf_wages == Decimal("7500.00")
    assert epf_lop.ee_pf == Decimal("900.00")

    # 4. ESI CEIL_RUPEE rounding (18150 * 0.75% = 136.125 -> 137; * 3.25% = 589.875 -> 590)
    esi_rule = resolve_effective_rule(
        rules, country_code="IN", rule_type="ESI", pay_period_start=d_start, pay_period_end=d_end
    )
    assert esi_rule is not None
    esi_in = calculate_esi(
        Decimal("18150.00"),
        full_month_esi_gross=Decimal("18150.00"),
        rules_jsonb=esi_rule.rules_jsonb,
    )
    assert esi_in.applicable is True
    assert esi_in.ee_esi == Decimal("137.00")
    assert esi_in.er_esi == Decimal("590.00")

    esi_above = calculate_esi(
        Decimal("22000.00"),
        full_month_esi_gross=Decimal("22000.00"),
        rules_jsonb=esi_rule.rules_jsonb,
    )
    assert esi_above.applicable is False
    assert esi_above.ee_esi == Decimal("0.00")

    # 5. Maharashtra PT gender exemption (<= ₹25k female = 0) & Feb ₹300 override
    mh_pt = resolve_effective_rule(
        rules,
        country_code="IN",
        rule_type="PT",
        state_code="MH",
        pay_period_start=d_start,
        pay_period_end=d_end,
    )
    assert mh_pt is not None
    pt_fem = calculate_pt(Decimal("22000.00"), pay_month=12, gender="female", rules_jsonb=mh_pt.rules_jsonb)
    pt_dec = calculate_pt(Decimal("22000.00"), pay_month=12, gender="male", rules_jsonb=mh_pt.rules_jsonb)
    pt_feb = calculate_pt(Decimal("22000.00"), pay_month=2, gender="male", rules_jsonb=mh_pt.rules_jsonb)
    assert pt_fem == Decimal("0.00")
    assert pt_dec == Decimal("200.00")
    assert pt_feb == Decimal("300.00")

    # 6. Maharashtra LWF (June & Dec only)
    mh_lwf = resolve_effective_rule(
        rules,
        country_code="IN",
        rule_type="LWF",
        state_code="MH",
        pay_period_start=d_start,
        pay_period_end=d_end,
    )
    assert mh_lwf is not None
    nov_lwf = calculate_lwf(Decimal("30000.00"), pay_month=11, rules_jsonb=mh_lwf.rules_jsonb)
    assert nov_lwf.ee_lwf == Decimal("0.00")
    dec_lwf = calculate_lwf(Decimal("30000.00"), pay_month=12, rules_jsonb=mh_lwf.rules_jsonb)
    assert dec_lwf.ee_lwf == Decimal("25.00")
    assert dec_lwf.er_lwf == Decimal("75.00")


def test_ca_golden_pack_tds_rebate_marginal_relief_old_regime_and_gratuity() -> None:
    rules = build_seed_india_rule_packs()
    d_start, d_end = date(2026, 12, 1), date(2026, 12, 31)
    tds_rule = resolve_effective_rule(
        rules, country_code="IN", rule_type="TDS", pay_period_start=d_start, pay_period_end=d_end
    )
    assert tds_rule is not None

    # 1. New Regime ₹12.75L gross -> ₹12.00L taxable after ₹75k std deduction -> ₹0 tax via 87A
    tds_zero = calculate_monthly_tds(
        regime="new",
        ytd_taxable_gross=Decimal("850000.00"),
        prev_employer_income=Decimal("0.00"),
        current_month_taxable_gross=Decimal("106250.00"),
        projected_monthly_taxable_gross=Decimal("106250.00"),
        remaining_future_months=3,
        ytd_tds_deducted=Decimal("0.00"),
        prev_employer_tds=Decimal("0.00"),
        annual_pt_deduction=Decimal("2400.00"),
        deductions_jsonb={},
        has_valid_pan=True,
        rules_jsonb=tds_rule.rules_jsonb,
    )
    assert tds_zero.net_taxable_income == Decimal("1200000.00")
    assert tds_zero.total_annual_tax == Decimal("0.00")
    assert tds_zero.monthly_tds == Decimal("0.00")

    # 2. New Regime Marginal Relief just above ₹12L taxable (Gross ₹12,90,000 -> Taxable ₹12,15,000)
    # Slab tax would be ₹62,250, Marginal Relief caps pre-cess tax at excess ₹15,000 (+4% cess = ₹15,600)
    tds_mr = calculate_monthly_tds(
        regime="new",
        ytd_taxable_gross=Decimal("1290000.00"),
        prev_employer_income=Decimal("0.00"),
        current_month_taxable_gross=Decimal("0.00"),
        projected_monthly_taxable_gross=Decimal("0.00"),
        remaining_future_months=0,
        ytd_tds_deducted=Decimal("0.00"),
        prev_employer_tds=Decimal("0.00"),
        annual_pt_deduction=Decimal("0.00"),
        deductions_jsonb={},
        has_valid_pan=True,
        rules_jsonb=tds_rule.rules_jsonb,
    )
    assert tds_mr.net_taxable_income == Decimal("1215000.00")
    assert tds_mr.total_annual_tax == Decimal("15600.00")

    # 3. Old Regime with 80C cap (₹2,00,000 claimed -> capped at ₹1,50,000) + Missing PAN Sec 206AA 20% floor
    tds_nopan = calculate_monthly_tds(
        regime="old",
        ytd_taxable_gross=Decimal("900000.00"),
        prev_employer_income=Decimal("0.00"),
        current_month_taxable_gross=Decimal("0.00"),
        projected_monthly_taxable_gross=Decimal("0.00"),
        remaining_future_months=0,
        ytd_tds_deducted=Decimal("0.00"),
        prev_employer_tds=Decimal("0.00"),
        annual_pt_deduction=Decimal("2400.00"),
        deductions_jsonb={"80C": "200000", "80D": "25000"},
        has_valid_pan=False,
        rules_jsonb=tds_rule.rules_jsonb,
    )
    # 900000 - 50000 (std) - 2400 (PT) - 150000 (80C capped) - 25000 (80D) = 672600
    assert tds_nopan.net_taxable_income == Decimal("672600.00")
    assert tds_nopan.higher_no_pan_applied is True

    # 4. Gratuity: 4y 7m rounds up to 5 years -> (52000 * 15 * 5) / 26 = 150000.00
    grat_rule = resolve_effective_rule(
        rules, country_code="IN", rule_type="GRATUITY", pay_period_start=d_start, pay_period_end=d_end
    )
    assert grat_rule is not None
    grat = calculate_gratuity(
        Decimal("52000.00"),
        completed_years=4,
        extra_months=7,
        rules_jsonb=grat_rule.rules_jsonb,
    )
    assert grat.eligible is True
    assert grat.counted_years == 5
    assert grat.total_gratuity == Decimal("150000.00")
    assert grat.exempt_gratuity == Decimal("150000.00")
    assert grat.taxable_gratuity == Decimal("0.00")


def test_denominators_mid_month_transfer_deduplication_arrears_and_fnf() -> None:
    fy, rem = indian_financial_year_info(2026, 12)
    assert fy == "2026-27"
    assert rem == 3

    assert compute_denominator_days(pay_year=2026, pay_month=2, day_calc_basis="calendar_days") == Decimal("28.00")
    assert compute_denominator_days(pay_year=2026, pay_month=12, day_calc_basis="fixed_30") == Decimal("30.00")
    wd = compute_denominator_days(
        pay_year=2026,
        pay_month=12,
        day_calc_basis="working_days",
        holidays={date(2026, 12, 25)},
        weekly_off_config={"days": ["SUN"], "alternating_saturdays": [2, 4]},
    )
    # Dec 2026 has 31 days - 4 Sundays - 2 alt Saturdays (12, 26) - 1 Friday holiday (25) = 24 working days
    assert wd == Decimal("24.00")

    # Backdated revision effective Nov 1 computed in Dec (delta = ₹10,000 for full Nov = ₹10,000)
    arr = compute_backdated_arrears(
        old_monthly_gross=Decimal("50000.00"),
        new_monthly_gross=Decimal("60000.00"),
        revision_effective_from=date(2026, 11, 1),
        current_period_start=date(2026, 12, 1),
    )
    assert arr == Decimal("10000.00")

    # Mid-month transfer across 2 branches (MH -> KA) on Dec 16:
    # Combined EPF must NOT exceed ₹1,800 ceiling and PT must NOT be double-charged!
    specs = parse_component_specs(list(DEFAULT_INDIA_SALARY_COMPONENTS))
    rules = build_seed_india_rule_packs()
    p_start, p_end = date(2026, 12, 1), date(2026, 12, 31)
    paid1, lop1 = compute_payable_and_lop_days(
        period_start=p_start,
        period_end=p_end,
        segment_start=date(2026, 12, 1),
        segment_end=date(2026, 12, 15),
        doj=date(2025, 1, 1),
        lwd=None,
        day_calc_basis="calendar_days",
        denominator_days=Decimal("31.00"),
        attendance_lop_days=Decimal("0.00"),
    )
    paid2, lop2 = compute_payable_and_lop_days(
        period_start=p_start,
        period_end=p_end,
        segment_start=date(2026, 12, 16),
        segment_end=date(2026, 12, 31),
        doj=date(2025, 1, 1),
        lwd=None,
        day_calc_basis="calendar_days",
        denominator_days=Decimal("31.00"),
        attendance_lop_days=Decimal("0.00"),
    )
    outputs = compute_segmented_employee_payroll(
        emp_code="EMP-101",
        emp_name="Rohan Das",
        gender="male",
        has_valid_pan=True,
        has_uan=True,
        has_esic=False,
        has_bank_account=True,
        payout_status="ready",
        is_dry_run=False,
        country_code="IN",
        pay_year=2026,
        pay_month=12,
        period_start=p_start,
        period_end=p_end,
        segments=[
            SegmentPayrollInput(
                segment_start=date(2026, 12, 1),
                segment_end=date(2026, 12, 15),
                state_code="MH",
                specs=specs,
                annual_ctc=Decimal("960000.00"),
                monthly_gross=Decimal("80000.00"),
                paid_days=paid1,
                lop_days=lop1,
                denominator_days=Decimal("31.00"),
                day_calc_basis="calendar_days",
            ),
            SegmentPayrollInput(
                segment_start=date(2026, 12, 16),
                segment_end=date(2026, 12, 31),
                state_code="KA",
                specs=specs,
                annual_ctc=Decimal("960000.00"),
                monthly_gross=Decimal("80000.00"),
                paid_days=paid2,
                lop_days=lop2,
                denominator_days=Decimal("31.00"),
                day_calc_basis="calendar_days",
            ),
        ],
        rules=rules,
    )
    assert len(outputs) == 2
    assert sum((o.ee_pf for o in outputs), Decimal("0.00")) == Decimal("1800.00")
    assert sum((o.ee_pt for o in outputs), Decimal("0.00")) == Decimal("200.00")

    # Negative Net Pay blocker when loan EMI exceeds net salary + F&F Gratuity check
    neg_out = compute_segmented_employee_payroll(
        emp_code="EMP-999",
        emp_name="Vikram Sen",
        gender="male",
        has_valid_pan=True,
        has_uan=True,
        has_esic=False,
        has_bank_account=False,
        payout_status="ready",
        is_dry_run=True,
        country_code="IN",
        pay_year=2026,
        pay_month=12,
        period_start=p_start,
        period_end=p_end,
        segments=[
            SegmentPayrollInput(
                segment_start=p_start,
                segment_end=p_end,
                state_code="KA",
                specs=specs,
                annual_ctc=Decimal("360000.00"),
                monthly_gross=Decimal("30000.00"),
                paid_days=Decimal("10.00"),
                lop_days=Decimal("21.00"),
                denominator_days=Decimal("31.00"),
                day_calc_basis="calendar_days",
            )
        ],
        rules=rules,
        loan_emi_amount=Decimal("60000.00"),
        fnf_input=FnfSettlementInput(encashable_leave_days=Decimal("2.00"), completed_service_years=5),
    )
    assert "NEGATIVE_NET_PAY:EMP-999" in neg_out[0].blockers
    assert any(ln.component_code == "GRATUITY" and ln.amount == Decimal("43269.00") for ln in neg_out[0].lines)
    assert neg_out[0].snapshot["watermark"] == "SANDBOX DRY-RUN — NOT FOR DISBURSEMENT"


def test_ytd_validation_mom_reconciliation_and_two_stage_lock_state_machine() -> None:
    with pytest.raises(ValidationError):
        validate_ytd_import(
            financial_year="2026-27",
            months_elapsed=4,
            ytd_gross=Decimal("100000.00"),
            ytd_tds=Decimal("120000.00"),  # impossible: TDS > Gross
            ytd_epf=Decimal("7200.00"),
            ytd_esi=Decimal("0.00"),
            ytd_pt=Decimal("800.00"),
            prev_emp_income=Decimal("0.00"),
            prev_emp_tds=Decimal("0.00"),
        )

    warnings = validate_ytd_import(
        financial_year="2026-27",
        months_elapsed=6,
        ytd_gross=Decimal("500000.00"),
        ytd_tds=Decimal("225000.00"),  # 45% -> anomaly warning
        ytd_epf=Decimal("10800.00"),
        ytd_esi=Decimal("0.00"),
        ytd_pt=Decimal("1200.00"),
        prev_emp_income=Decimal("0.00"),
        prev_emp_tds=Decimal("0.00"),
    )
    assert any("HIGH_YTD_TDS_RATIO" in w for w in warnings)

    recon = compute_mom_reconciliation(
        current_by_emp={"EMP01": ("Asha", Decimal("60000.00"), Decimal("52000.00"), Decimal("8000.00"))},
        previous_by_emp={"EMP01": ("Asha", Decimal("50000.00"), Decimal("44000.00"), Decimal("6000.00"))},
    )
    assert recon.gross_delta == Decimal("10000.00")
    assert recon.employee_variances[0]["tag"] == "HIGH_VARIANCE"

    maker = uuid.uuid4()
    checker = uuid.uuid4()

    # 1. Dry-run side-effect blocker
    with pytest.raises(ConflictError) as exc_dry:
        validate_payroll_transition(
            current_status="draft",
            target_action="submit_for_approval",
            is_dry_run=True,
            blockers=[],
            maker_membership_id=maker,
            actor_membership_id=maker,
            is_company_owner=False,
        )
    assert exc_dry.value.code == "DRY_RUN_SIDE_EFFECT_BLOCKED"

    # 2. Maker cannot self-approve Stage 1
    with pytest.raises(ForbiddenError) as exc_mc:
        validate_payroll_transition(
            current_status="pending_approval",
            target_action="approve_stage1",
            is_dry_run=False,
            blockers=[],
            maker_membership_id=maker,
            actor_membership_id=maker,
            is_company_owner=False,
        )
    assert exc_mc.value.code == "MAKER_CHECKER_CONFLICT"

    # 3. Independent Finance Checker approves Stage 1
    st1 = validate_payroll_transition(
        current_status="pending_approval",
        target_action="approve_stage1",
        is_dry_run=False,
        blockers=[],
        maker_membership_id=maker,
        actor_membership_id=checker,
        is_company_owner=False,
    )
    assert st1 == "approved_pre_disbursement"

    # 4. Non-owner or missing MFA blocked from Stage 1 unlock; Owner + MFA + reason unlocks
    with pytest.raises(ForbiddenError) as exc_mfa:
        validate_payroll_transition(
            current_status="approved_pre_disbursement",
            target_action="unlock_stage1",
            is_dry_run=False,
            blockers=[],
            maker_membership_id=maker,
            actor_membership_id=checker,
            is_company_owner=True,
            mfa_verified=False,
            unlock_reason="Correction for missing incentive",
        )
    assert exc_mfa.value.code == "MFA_REQUIRED_FOR_UNLOCK"

    unlocked = validate_payroll_transition(
        current_status="approved_pre_disbursement",
        target_action="unlock_stage1",
        is_dry_run=False,
        blockers=[],
        maker_membership_id=maker,
        actor_membership_id=checker,
        is_company_owner=True,
        mfa_verified=True,
        unlock_reason="Correction for missing December sales incentive",
    )
    assert unlocked == "draft"

    # 5. Stage 2 Disbursed & Finalized is strictly immutable forever
    with pytest.raises(ConflictError) as exc_imm:
        validate_payroll_transition(
            current_status="disbursed_finalized",
            target_action="unlock_stage1",
            is_dry_run=False,
            blockers=[],
            maker_membership_id=maker,
            actor_membership_id=checker,
            is_company_owner=True,
            mfa_verified=True,
            unlock_reason="Trying to unlock finalized run",
        )
    assert exc_imm.value.code == "PAYROLL_FINALIZED_IMMUTABLE"


def test_exports_neft_on_hold_exclusion_ecr_encrypted_pdf_and_4_celery_queues() -> None:
    # 1. NEFT excludes on_hold items; off-cycle hold release includes them without re-taxing
    rows = [
        BankPayoutRow(
            emp_code="EMP01",
            beneficiary_name="Priya Nair",
            bank_account_no="001122334455",
            bank_ifsc="HDFC0001234",
            bank_name="HDFC Bank",
            amount=Decimal("72500.00"),
            payout_status="ready",
            narration="SALARY 2026-12",
        ),
        BankPayoutRow(
            emp_code="EMP02",
            beneficiary_name="Sneha Iyer",
            bank_account_no="998877665544",
            bank_ifsc="HDFC0001234",
            bank_name="HDFC Bank",
            amount=Decimal("50010.00"),
            payout_status="on_hold",
            narration="SALARY 2026-12",
        ),
    ]
    neft_csv, cnt, total = generate_bank_neft_csv(rows, bank_format="HDFC")
    assert cnt == 1
    assert total == Decimal("72500.00")
    assert "EMP01" in neft_csv
    assert "EMP02" not in neft_csv

    # 2. EPF ECR v2 `#~#` 11-column specification
    ecr = generate_epf_ecr_txt(
        [
            EcrMemberRow(
                uan="100987654321",
                member_name="Priya Nair",
                gross_wages=Decimal("85000.00"),
                epf_wages=Decimal("15000.00"),
                eps_wages=Decimal("15000.00"),
                edli_wages=Decimal("15000.00"),
                ee_pf=Decimal("1800.00"),
                er_eps=Decimal("1250.00"),
                er_epf_diff=Decimal("550.00"),
                ncp_days=Decimal("0.00"),
            )
        ]
    )
    assert ecr.strip() == "100987654321#~#PRIYA NAIR#~#85000#~#15000#~#15000#~#15000#~#1800#~#1250#~#550#~#0#~#0"

    # 3. Payslip PDF-1.4 generation + Password formula + AES envelope roundtrip
    pw, hint = derive_payslip_password(
        pan_plain="ABCDE1234F",
        first_name="Priya",
        dob=date(1995, 8, 15),
    )
    assert pw == "ABCD1508"
    assert pw not in hint  # Formula hint never leaks raw password

    raw_pdf = build_payslip_pdf_bytes(
        {
            "pay_year": 2026,
            "pay_month": 12,
            "emp_name": "Priya Nair",
            "emp_code": "EMP01",
            "state_code": "KA",
            "segment_start": "2026-12-01",
            "segment_end": "2026-12-31",
            "paid_days": "31.00",
            "lop_days": "0.00",
            "denominator_days": "31.00",
            "gross_pay": "85000.00",
            "total_deductions": "12500.00",
            "net_pay": "72500.00",
            "tax_regime": "new",
            "lines": [{"name": "Basic Salary", "category": "earning", "amount": "42500.00"}],
        },
        company_name="KaryaHR Demo Pvt Ltd",
    )
    assert raw_pdf.startswith(b"%PDF-1.4")

    enc_blob = encrypt_payslip_pdf(raw_pdf, user_password=pw)
    with pytest.raises(ForbiddenError) as exc_req:
        decrypt_payslip_pdf(enc_blob, supplied_password=None)
    assert exc_req.value.code == "PAYSLIP_PASSWORD_REQUIRED"

    with pytest.raises(ForbiddenError) as exc_bad:
        decrypt_payslip_pdf(enc_blob, supplied_password="WRONG9999")
    assert exc_bad.value.code == "INVALID_PAYSLIP_PASSWORD"

    dec_pdf = decrypt_payslip_pdf(enc_blob, supplied_password="ABCD1508")
    assert dec_pdf == raw_pdf

    # 4. BUG-012: 4 isolated Celery queues & 25-employee chunking
    assert CELERY_QUEUE_NAMES == ("critical_payroll", "pdf_exports", "notifications", "bulk_imports")
    configured_queues = {q.name for q in celery_app.conf.task_queues}
    assert configured_queues == set(CELERY_QUEUE_NAMES)

    chunks = chunk_items(list(range(60)), chunk_size=PAYSLIP_CHUNK_SIZE)
    assert [len(c) for c in chunks] == [25, 25, 10]
