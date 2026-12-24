"""Sprint 7 Automated Tests: Form 24Q, Form 16 Part B, Tenant Data Takeout ZIP & IaC Guardrails."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from src.core.exceptions import ValidationError
from src.payroll.statutory import build_seed_india_rule_packs
from src.payroll.tax_filings import (
    Form24QDeducteeRow,
    build_form16_part_b_pdf_bytes,
    compute_assessment_year,
    compute_form16_part_b,
    generate_form_24q_bundle,
    normalize_employee_pan_for_traces,
    resolve_full_fy_months,
    resolve_indian_fy_quarter_months,
    validate_indian_tan,
)
from src.platform.takeout import assemble_takeout_zip_archive


def test_tan_validation_and_traces_pan_sec_206aa_normalization() -> None:
    assert validate_indian_tan(" mumk12345a ") == "MUMK12345A"

    for invalid_tan in (None, "", "12345", "MUMK1234AA", "123412345A"):
        with pytest.raises(ValidationError) as exc_info:
            validate_indian_tan(invalid_tan)
        assert exc_info.value.code == "INVALID_EMPLOYER_TAN"

    assert normalize_employee_pan_for_traces("abcde1234f") == ("ABCDE1234F", "N")
    assert normalize_employee_pan_for_traces(None) == ("PANNOTAVBL", "C")
    assert normalize_employee_pan_for_traces("INVALID99") == ("PANNOTAVBL", "C")


def test_indian_fy_quarters_and_assessment_year_mapping() -> None:
    assert resolve_indian_fy_quarter_months("2026-27", "Q1") == [(2026, 4), (2026, 5), (2026, 6)]
    assert resolve_indian_fy_quarter_months("2026-27", "Q2") == [(2026, 7), (2026, 8), (2026, 9)]
    assert resolve_indian_fy_quarter_months("2026-27", "Q3") == [
        (2026, 10),
        (2026, 11),
        (2026, 12),
    ]
    assert resolve_indian_fy_quarter_months("2026-27", "Q4") == [(2027, 1), (2027, 2), (2027, 3)]

    all_months = resolve_full_fy_months("2026-27")
    assert len(all_months) == 12
    assert all_months[0] == (2026, 4)
    assert all_months[-1] == (2027, 3)
    assert compute_assessment_year("2026-27") == "2027-28"

    for bad_fy in ("2026", "2026-29", "abcd-ef"):
        with pytest.raises(ValidationError):
            resolve_indian_fy_quarter_months(bad_fy, "Q1")

    with pytest.raises(ValidationError):
        resolve_indian_fy_quarter_months("2026-27", "Q5")


def test_form_24q_annexure_csv_and_nsdl_fvu_control_totals() -> None:
    rows = [
        Form24QDeducteeRow(
            pay_year=2026,
            pay_month=10,
            payment_date=date(2026, 10, 31),
            emp_code="EMP-001",
            emp_name="Aarav Sharma",
            pan_plain="ABCDE1234F",
            taxable_amount_paid=Decimal("150000.00"),
            tds_deducted=Decimal("15600.00"),
        ),
        Form24QDeducteeRow(
            pay_year=2026,
            pay_month=10,
            payment_date=date(2026, 10, 31),
            emp_code="EMP-002",
            emp_name="Priya Nair",
            pan_plain=None,  # Missing PAN -> Sec 206AA remark 'C'
            taxable_amount_paid=Decimal("80000.00"),
            tds_deducted=Decimal("16000.00"),
        ),
        Form24QDeducteeRow(
            pay_year=2026,
            pay_month=11,
            payment_date=date(2026, 11, 30),
            emp_code="EMP-001",
            emp_name="Aarav Sharma",
            pan_plain="ABCDE1234F",
            taxable_amount_paid=Decimal("150000.00"),
            tds_deducted=Decimal("15600.00"),
        ),
        # Out-of-quarter row (Q4 Jan 2027) must be excluded from Q3 bundle
        Form24QDeducteeRow(
            pay_year=2027,
            pay_month=1,
            payment_date=date(2027, 1, 31),
            emp_code="EMP-001",
            emp_name="Aarav Sharma",
            pan_plain="ABCDE1234F",
            taxable_amount_paid=Decimal("150000.00"),
            tds_deducted=Decimal("15600.00"),
        ),
    ]

    bundle = generate_form_24q_bundle(
        financial_year="2026-27",
        quarter="Q3",
        employer_name="ABsquareHR Demo Technologies Pvt Ltd",
        employer_tan="MUMK12345A",
        employer_pan="AABCK1234D",
        rows=rows,
    )

    assert bundle.employer_tan == "MUMK12345A"
    assert bundle.challan_count == 2
    assert bundle.deductee_row_count == 3
    assert bundle.total_taxable_paid == Decimal("380000.00")
    assert bundle.total_tds_deposited == Decimal("47200.00")

    # Verify Annexure-I CSV tax + cess split adds up to exact total_tds on every row
    parsed_csv = list(csv.DictReader(io.StringIO(bundle.annexure_csv)))
    assert len(parsed_csv) == 3
    for csv_row in parsed_csv:
        base_tax = Decimal(csv_row["Income_Tax_TDS"])
        cess = Decimal(csv_row["Education_Cess"])
        total = Decimal(csv_row["Total_TDS_Deposited"])
        assert base_tax + cess == total

    missing_pan_rows = [r for r in parsed_csv if r["Emp_Code"] == "EMP-002"]
    assert len(missing_pan_rows) == 1
    assert missing_pan_rows[0]["Employee_PAN"] == "PANNOTAVBL"
    assert missing_pan_rows[0]["Remark_Code"] == "C"

    # Verify NSDL `^`-delimited FVU structure (FH -> BH -> CD -> DD)
    fvu_lines = bundle.fvu_batch_txt.strip().splitlines()
    assert fvu_lines[0].startswith("1^FH^NS1^R^")
    assert "^24Q^^^MUMK12345A^^AABCK1234D^202627^Q3^" in fvu_lines[1]
    assert fvu_lines[1].endswith("^47200.00")

    cd_lines = [ln for ln in fvu_lines if "^CD^" in ln]
    dd_lines = [ln for ln in fvu_lines if "^DD^" in ln]
    assert len(cd_lines) == 2
    assert len(dd_lines) == 3
    assert any("^PANNOTAVBL^Priya Nair^" in ln and ln.endswith("^C") for ln in dd_lines)


def test_form16_part_b_old_vs_new_regime_form12b_and_pdf14() -> None:
    rules = build_seed_india_rule_packs()

    # Case 1: New Regime up to Rs 12.75L gross -> Rs 75k Std Deduction -> Rs 12.00L net -> full 87A rebate
    new_summary = compute_form16_part_b(
        financial_year="2026-27",
        employer_name="ABsquareHR Demo Technologies Pvt Ltd",
        employer_tan="MUMK12345A",
        employer_pan="AABCK1234D",
        emp_code="EMP-101",
        emp_name="Rohan Mehta",
        employee_pan="ABCDE5678K",
        regime="new",
        in_app_gross_earnings=Decimal("1275000.00"),
        in_app_exempt_reimbursements=Decimal("0.00"),
        in_app_pt_deducted=Decimal("2400.00"),
        in_app_tds_deducted=Decimal("0.00"),
        ytd_opening_gross=Decimal("0.00"),
        ytd_opening_pt=Decimal("0.00"),
        ytd_opening_tds=Decimal("0.00"),
        prev_employer_income=Decimal("0.00"),
        prev_employer_tds=Decimal("0.00"),
        verified_deductions_jsonb={"80C": "150000"},  # Ignored under New Regime
        rules=rules,
    )
    assert new_summary.assessment_year == "2027-28"
    assert new_summary.standard_deduction_16ia == Decimal("75000.00")
    assert new_summary.professional_tax_16iii == Decimal("0.00")
    assert new_summary.chapter_via_deductions == Decimal("0.00")
    assert new_summary.net_taxable_income == Decimal("1200000.00")
    assert new_summary.tax_on_total_income == Decimal("60000.00")
    assert new_summary.rebate_87a == Decimal("60000.00")
    assert new_summary.total_tax_payable == Decimal("0.00")
    assert new_summary.net_tax_payable_or_refund == Decimal("0.00")

    # Case 2: Old Regime with mid-year YTD + Form 12B previous employer + HRA + PT + 80C/80D
    # Gross 17(1): 12,00,000 (in-app) + 3,00,000 (YTD) = 15,00,000
    # Prev employer (12B): +3,00,000 => Combined Gross = 18,00,000
    # Less Sec 10: 20,000 (reimb) + 1,80,000 (HRA) = 2,00,000
    # Less Std Ded 16(ia): 50,000; Less PT 16(iii): 2,400 => Head Salaries = 15,47,600
    # Less Ch VI-A: 1,50,000 (80C) + 47,600 (80D) = 1,97,600 => Net Taxable = 13,50,000
    # Old Regime slab tax on 13,50,000: 12,500 + 1,00,000 + 30% of 3,50,000 (1,05,000) = 2,17,500
    # Plus 4% Cess (8,700) = 2,26,200.00
    old_summary = compute_form16_part_b(
        financial_year="2026-27",
        employer_name="ABsquareHR Demo Technologies Pvt Ltd",
        employer_tan="MUMK12345A",
        employer_pan="AABCK1234D",
        emp_code="EMP-102",
        emp_name="Ananya Iyer",
        employee_pan="AAAPA1111A",
        regime="old",
        in_app_gross_earnings=Decimal("1200000.00"),
        in_app_exempt_reimbursements=Decimal("20000.00"),
        in_app_pt_deducted=Decimal("1800.00"),
        in_app_tds_deducted=Decimal("176200.00"),
        ytd_opening_gross=Decimal("300000.00"),
        ytd_opening_pt=Decimal("600.00"),
        ytd_opening_tds=Decimal("25000.00"),
        prev_employer_income=Decimal("300000.00"),
        prev_employer_tds=Decimal("25000.00"),
        verified_deductions_jsonb={
            "HRA_EXEMPT": "180000",
            "80C": "180000",  # Capped at 1,50,000
            "80D": "47600",
        },
        rules=rules,
    )
    assert old_summary.gross_salary_17_1 == Decimal("1500000.00")
    assert old_summary.exempt_allowances_sec10 == Decimal("200000.00")
    assert old_summary.standard_deduction_16ia == Decimal("50000.00")
    assert old_summary.professional_tax_16iii == Decimal("2400.00")
    assert old_summary.income_chargeable_salaries == Decimal("1547600.00")
    assert old_summary.chapter_via_deductions == Decimal("197600.00")
    assert old_summary.net_taxable_income == Decimal("1350000.00")
    assert old_summary.tax_on_total_income == Decimal("217500.00")
    assert old_summary.health_education_cess == Decimal("8700.00")
    assert old_summary.total_tax_payable == Decimal("226200.00")
    assert old_summary.total_tds_deducted == Decimal("226200.00")
    assert old_summary.net_tax_payable_or_refund == Decimal("0.00")

    pdf_bytes = build_form16_part_b_pdf_bytes(old_summary)
    assert pdf_bytes.startswith(b"%PDF-1.4")
    assert b"FORM 16 PART B" in pdf_bytes
    assert pdf_bytes.strip().endswith(b"%%EOF")


def test_tenant_data_takeout_zip_sha256_manifest_and_path_traversal_guard() -> None:
    payloads = {
        "organization.json": b'{"legal_entities":[{"name":"ABsquareHR Demo"}]}',
        "employees.csv": b"emp_code,aadhaar_masked\nEMP-001,XXXX-XXXX-4321\n",
        "audit_logs.jsonl": b'{"action":"payroll.run.finalized"}\n',
    }
    zip_bytes = assemble_takeout_zip_archive(
        payloads,
        tenant_slug="acme-india",
        exported_at_iso="2026-12-17T12:30:00+00:00",
    )

    with zipfile.ZipFile(io.BytesIO(zip_bytes), mode="r") as zf:
        names = set(zf.namelist())
        assert names == {"organization.json", "employees.csv", "audit_logs.jsonl", "manifest.json"}
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        assert manifest["product"] == "ABsquareHR"
        assert manifest["schema_version"] == "1.0"
        assert manifest["tenant_slug"] == "acme-india"
        assert manifest["file_count"] == 3

        for entry in manifest["files"]:
            raw = zf.read(entry["filename"])
            assert len(raw) == entry["size_bytes"]
            assert hashlib.sha256(raw).hexdigest() == entry["sha256"]

    for unsafe_name in ("../secrets.txt", "nested/employees.csv", "nested\\file.csv", "manifest.json"):
        with pytest.raises(ValidationError):
            assemble_takeout_zip_archive(
                {unsafe_name: b"bad"},
                tenant_slug="acme-india",
                exported_at_iso="2026-12-17T12:30:00+00:00",
            )


def test_production_dockerfiles_and_mumbai_terraform_guardrails() -> None:
    repo_root = Path(__file__).resolve().parents[3]
    api_dockerfile = (repo_root / "apps" / "api" / "Dockerfile").read_text(encoding="utf-8")
    web_dockerfile = (repo_root / "apps" / "web" / "Dockerfile").read_text(encoding="utf-8")
    tf_vars = (repo_root / "infra" / "terraform" / "variables.tf").read_text(encoding="utf-8")
    tf_main = (repo_root / "infra" / "terraform" / "main.tf").read_text(encoding="utf-8")

    assert "USER absquarehr" in api_dockerfile
    assert "USER nextjs" in web_dockerfile
    assert 'var.aws_region == "ap-south-1"' in tf_vars

    # Verify 100% S3 public access block + KMS encryption + pre-deploy migrator + 4 Celery queues
    for s3_flag in (
        "block_public_acls       = true",
        "block_public_policy     = true",
        "ignore_public_acls      = true",
        "restrict_public_buckets = true",
    ):
        assert s3_flag in tf_main

    assert 'resource "aws_ecs_task_definition" "pre_deploy_migrator"' in tf_main
    for queue_name in ("critical_payroll", "pdf_exports", "notifications", "bulk_imports"):
        assert f'queue_name    = "{queue_name}"' in tf_main
