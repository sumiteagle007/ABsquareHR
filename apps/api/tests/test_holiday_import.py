"""Holiday list upload parsing for Excel and CSV files."""

from __future__ import annotations

import uuid

import pytest

from src.attendance.holiday_import import generate_holiday_import_template, parse_holiday_upload
from src.core.exceptions import ValidationError


def test_csv_upload_accepts_company_and_branch_holidays() -> None:
    branch_id = uuid.uuid4()
    content = (
        b"holiday_date,name,branch_name,is_optional\n"
        b"2026-01-26,Republic Day,,no\n"
        b"26/01/2027,Republic Day,,yes\n"
        b"2026-11-01,State Formation Day,Bengaluru,yes\n"
    )

    preview = parse_holiday_upload(
        content,
        filename="holidays.csv",
        branches_by_name={"bengaluru": branch_id},
        existing_keys=set(),
    )

    assert preview.error_count == 0
    assert preview.valid_count == 3
    assert preview.valid_rows[0].branch_id is None
    assert preview.valid_rows[0].is_optional is False
    assert preview.valid_rows[1].holiday_date.isoformat() == "2027-01-26"
    assert preview.valid_rows[1].is_optional is True
    assert preview.valid_rows[2].branch_id == branch_id


def test_upload_reports_unknown_branch_and_duplicate_dates() -> None:
    content = (
        b"holiday_date,name,branch_name,is_optional\n"
        b"2026-01-26,Republic Day,Pune,no\n"
        b"2026-08-15,Independence Day,,no\n"
        b"2026-08-15,Independence Day again,,yes\n"
        b"not-a-date,Bad Date,,maybe\n"
    )

    preview = parse_holiday_upload(
        content,
        filename="holidays.csv",
        branches_by_name={},
        existing_keys=set(),
    )

    fields = {(error.row_number, error.field) for error in preview.errors}
    assert (2, "branch_name") in fields
    assert (4, "holiday_date") in fields
    assert (5, "holiday_date") in fields
    assert (5, "is_optional") in fields
    assert preview.valid_count == 1


def test_xlsx_template_parses_when_the_sample_branch_exists() -> None:
    branch_id = uuid.uuid4()
    preview = parse_holiday_upload(
        generate_holiday_import_template(),
        filename="absquarehr_holiday_list.xlsx",
        branches_by_name={"bengaluru": branch_id},
        existing_keys=set(),
    )
    assert preview.valid_count == 3
    assert preview.valid_rows[2].is_optional is True


def test_existing_holiday_is_rejected_before_commit() -> None:
    from datetime import date

    content = b"holiday_date,name,branch_name,is_optional\n2026-01-26,Republic Day,,no\n"
    preview = parse_holiday_upload(
        content,
        filename="holidays.csv",
        branches_by_name={},
        existing_keys={(date(2026, 1, 26), None)},
    )
    assert preview.valid_count == 0
    assert preview.errors[0].field == "holiday_date"


def test_oversized_file_is_rejected() -> None:
    with pytest.raises(ValidationError):
        parse_holiday_upload(b"x" * 1_000_001, filename="holidays.csv", branches_by_name={}, existing_keys=set())
