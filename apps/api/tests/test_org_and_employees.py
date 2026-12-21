"""Tests for Org/Employee cycles, RBAC redaction, Aadhaar masking & Bulk Excel Import."""

from __future__ import annotations

import io
import uuid
from datetime import date
from decimal import Decimal

import pytest
from openpyxl import Workbook

from src.core.exceptions import ConflictError
from src.employees.bulk_import import (
    TEMPLATE_HEADERS,
    generate_employee_import_template,
    parse_and_validate_employee_excel,
)
from src.employees.schemas import CompHistoryItem, DocumentItem
from src.employees.validation import (
    extract_aadhaar_last4,
    filter_employee_fields_by_permissions,
    mask_bank_account,
    validate_no_reporting_cycle,
    validate_non_overlapping_effective_date,
)
from src.org.service import validate_department_no_cycle


def test_department_and_employee_cycle_detection() -> None:
    d1, d2, d3 = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    dept_map: dict[uuid.UUID, uuid.UUID | None] = {d1: None, d2: d1, d3: d2}

    with pytest.raises(ConflictError):
        validate_department_no_cycle(d1, d1, dept_map)

    with pytest.raises(ConflictError):
        validate_department_no_cycle(d1, d3, dept_map)

    validate_department_no_cycle(d3, d1, dept_map)  # valid parent change

    e1, e2, e3 = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    emp_map: dict[uuid.UUID, uuid.UUID | None] = {e1: None, e2: e1, e3: e2}
    with pytest.raises(ConflictError):
        validate_no_reporting_cycle(e1, e1, emp_map)
    with pytest.raises(ConflictError):
        validate_no_reporting_cycle(e1, e3, emp_map)
    validate_no_reporting_cycle(e3, e1, emp_map)


def test_effective_dated_overlap_and_prior_closing_date() -> None:
    existing = [(date(2026, 4, 1), None)]
    with pytest.raises(ConflictError):
        validate_non_overlapping_effective_date(existing, date(2026, 4, 1))
    with pytest.raises(ConflictError):
        validate_non_overlapping_effective_date(existing, date(2026, 3, 15))

    close_dt = validate_non_overlapping_effective_date(existing, date(2026, 10, 1))
    assert close_dt == date(2026, 9, 30)

    closed_history = [(date(2026, 1, 1), date(2026, 3, 31)), (date(2026, 4, 1), None)]
    with pytest.raises(ConflictError):
        validate_non_overlapping_effective_date(closed_history, date(2026, 2, 15))


def test_aadhaar_minimization_and_bank_masking() -> None:
    assert extract_aadhaar_last4("1234-5678-9012") == "9012"
    assert extract_aadhaar_last4("1234 5678 4321") == "4321"
    assert extract_aadhaar_last4("9999") == "9999"
    assert extract_aadhaar_last4(None) is None

    with pytest.raises(ConflictError):
        extract_aadhaar_last4("123456")

    assert mask_bank_account("123456789012") == "XXXXXXXX9012"
    assert mask_bank_account("1234") == "XXXX"


def test_sensitive_field_redaction_and_kyc_vs_tax_proof_split() -> None:
    comp_rows = [
        CompHistoryItem(
            id=uuid.uuid4(),
            effective_from=date(2026, 4, 1),
            effective_to=None,
            annual_ctc=Decimal("1200000.00"),
            monthly_gross=Decimal("100000.00"),
            components={},
            revision_reason="hire",
            arrears_processed=True,
        )
    ]
    docs = [
        DocumentItem(
            id=uuid.uuid4(),
            doc_type="passport",
            sensitivity_class="kyc",
            file_name="passport.pdf",
            scan_status="clean",
            verification_status="verified",
            expiry_date=None,
        ),
        DocumentItem(
            id=uuid.uuid4(),
            doc_type="rent_receipt",
            sensitivity_class="tax_proofs",
            file_name="rent_80gg.pdf",
            scan_status="clean",
            verification_status="pending",
            expiry_date=None,
        ),
    ]

    # 1. Reporting Manager: zero salary, zero sensitive IDs, zero KYC/tax docs
    sens, comp, fdocs = filter_employee_fields_by_permissions(
        actor_sensitive_flags=set(),
        is_self=False,
        raw_pan="ABCDE1234F",
        aadhaar_last4="9012",
        uan="1001",
        esic_no=None,
        raw_bank_account="123456789012",
        bank_ifsc="HDFC0001234",
        bank_name="HDFC",
        comp_history=comp_rows,
        documents=docs,
    )
    assert sens is None
    assert comp is None
    assert fdocs == []

    # 2. HR Executive: sees KYC docs & statutory IDs, zero compensation, zero bank, zero tax proofs
    sens_hr, comp_hr, docs_hr = filter_employee_fields_by_permissions(
        actor_sensitive_flags={"emp.statutory_ids.view", "emp.documents.kyc"},
        is_self=False,
        raw_pan="ABCDE1234F",
        aadhaar_last4="9012",
        uan="1001",
        esic_no=None,
        raw_bank_account="123456789012",
        bank_ifsc="HDFC0001234",
        bank_name="HDFC",
        comp_history=comp_rows,
        documents=docs,
    )
    assert comp_hr is None
    assert sens_hr is not None and sens_hr.pan == "ABCDE1234F"
    assert sens_hr.bank_account_masked is None
    assert [d.doc_type for d in docs_hr] == ["passport"]

    # 3. Finance Manager: sees tax_proofs + compensation + masked bank, zero KYC passport
    sens_fin, comp_fin, docs_fin = filter_employee_fields_by_permissions(
        actor_sensitive_flags={
            "emp.compensation.view",
            "emp.bank.view",
            "emp.statutory_ids.view",
            "emp.documents.tax_proofs",
        },
        is_self=False,
        raw_pan="ABCDE1234F",
        aadhaar_last4="9012",
        uan="1001",
        esic_no=None,
        raw_bank_account="123456789012",
        bank_ifsc="HDFC0001234",
        bank_name="HDFC",
        comp_history=comp_rows,
        documents=docs,
    )
    assert comp_fin is not None and len(comp_fin) == 1
    assert sens_fin is not None and sens_fin.bank_account_masked == "XXXXXXXX9012"
    assert [d.doc_type for d in docs_fin] == ["rent_receipt"]


def test_bulk_excel_template_and_validation_preview() -> None:
    tpl_bytes = generate_employee_import_template()
    assert len(tpl_bytes) > 1000

    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(list(TEMPLATE_HEADERS))
    # Valid row
    ws.append(
        [
            "EMP-0101",
            "Rohan",
            "Das",
            "rohan@acme.in",
            "2026-12-01",
            "full_time",
            "Mumbai HQ",
            "Engineering",
            "Software Engineer",
            "1500000",
            "ABCDE1234F",
            "987654321012",
            "HDFC0001234",
        ]
    )
    # Invalid row: duplicate email + bad PAN + bad IFSC + negative CTC + unknown branch
    ws.append(
        [
            "EMP-0102",
            "Bad",
            "Row",
            "rohan@acme.in",
            "2026-12-01",
            "full_time",
            "Delhi",
            "Engineering",
            "Software Engineer",
            "-500",
            "INVALID",
            "123",
            "BADIFSC",
        ]
    )
    buf = io.BytesIO()
    wb.save(buf)

    preview = parse_and_validate_employee_excel(
        buf.getvalue(),
        existing_emp_codes=set(),
        existing_emails=set(),
        valid_branches={"Mumbai HQ"},
        valid_departments={"Engineering"},
        valid_designations={"Software Engineer"},
    )
    assert preview.total_rows == 2
    assert preview.valid_count == 1
    assert preview.valid_rows[0].annual_ctc == Decimal("1500000")
    assert preview.error_count == 5
    err_fields = {e.field for e in preview.errors}
    assert err_fields == {"work_email", "branch_name", "annual_ctc", "pan", "bank_ifsc"}
