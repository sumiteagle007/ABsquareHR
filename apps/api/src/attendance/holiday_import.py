"""Excel and CSV holiday-calendar template, parser, and row validation."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import date, datetime

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

from src.attendance.schemas import (
    HolidayImportPreviewResponse,
    HolidayImportRowError,
    HolidayImportValidRow,
)
from src.core.exceptions import ValidationError

TEMPLATE_HEADERS: tuple[str, ...] = ("holiday_date", "name", "branch_name", "is_optional")
MAX_HOLIDAY_IMPORT_ROWS = 500
MAX_HOLIDAY_IMPORT_BYTES = 1_000_000
_TRUE_VALUES = {"1", "true", "yes", "y", "optional"}
_FALSE_VALUES = {"", "0", "false", "no", "n"}


def generate_holiday_import_template(*, as_csv: bool = False) -> bytes:
    """Build a holiday upload template. Leave branch_name blank for every branch."""
    sample = [
        ["2026-01-26", "Republic Day", "", "no"],
        ["2026-08-15", "Independence Day", "", "no"],
        ["2026-11-01", "State Formation Day", "Bengaluru", "yes"],
    ]
    if as_csv:
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(TEMPLATE_HEADERS)
        writer.writerows(sample)
        return buf.getvalue().encode("utf-8")

    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Holidays"
    header_fill = PatternFill(start_color="EEF2FF", end_color="EEF2FF", fill_type="solid")
    header_font = Font(bold=True, color="3730A3")
    ws.append(list(TEMPLATE_HEADERS))
    for col_idx in range(1, len(TEMPLATE_HEADERS) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        ws.column_dimensions[cell.column_letter].width = 22
    for row in sample:
        ws.append(row)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _cell_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip()


def _parse_date(value: object) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = _cell_text(value)
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(text[:10], fmt).date()
        except ValueError:
            continue
    return None


def _parse_optional(value: object) -> bool | None:
    text = _cell_text(value).lower()
    if text in _TRUE_VALUES:
        return True
    if text in _FALSE_VALUES:
        return False
    return None


def _rows_from_xlsx(file_bytes: bytes) -> list[tuple[int, dict[str, object]]]:
    wb = load_workbook(filename=io.BytesIO(file_bytes), read_only=True, data_only=True)
    ws = wb.active
    if ws is None:
        raise ValidationError("The workbook has no sheet to read.")
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise ValidationError("The workbook is empty.")
    return _indexed_rows(rows)


def _rows_from_csv(file_bytes: bytes) -> list[tuple[int, dict[str, object]]]:
    try:
        text = file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationError("Save the CSV file as UTF-8 and upload it again.") from exc
    parsed = list(csv.reader(io.StringIO(text)))
    if not parsed:
        raise ValidationError("The CSV file is empty.")
    return _indexed_rows([tuple(row) for row in parsed])


def _indexed_rows(rows: list[tuple[object, ...]]) -> list[tuple[int, dict[str, object]]]:
    headers = [_cell_text(cell).lower() for cell in rows[0]]
    missing = [name for name in ("holiday_date", "name") if name not in headers]
    if missing:
        raise ValidationError(
            "The file needs these column headings: holiday_date, name, branch_name, is_optional."
        )
    indexed: list[tuple[int, dict[str, object]]] = []
    for offset, raw in enumerate(rows[1:], start=2):
        if all(_cell_text(cell) == "" for cell in raw):
            continue
        record = {
            headers[idx]: raw[idx] if idx < len(raw) else ""
            for idx in range(len(headers))
            if headers[idx]
        }
        indexed.append((offset, record))
    return indexed


def parse_holiday_upload(
    file_bytes: bytes,
    *,
    filename: str,
    branches_by_name: dict[str, uuid.UUID],
    existing_keys: set[tuple[date, uuid.UUID | None]],
) -> HolidayImportPreviewResponse:
    """Validate an uploaded holiday workbook or CSV without writing any rows."""
    if len(file_bytes) > MAX_HOLIDAY_IMPORT_BYTES:
        raise ValidationError("The holiday file must be 1 MB or smaller.")
    lowered = filename.lower()
    if lowered.endswith(".csv"):
        parsed = _rows_from_csv(file_bytes)
    elif lowered.endswith(".xlsx") or file_bytes.startswith(b"PK"):
        parsed = _rows_from_xlsx(file_bytes)
    else:
        parsed = _rows_from_csv(file_bytes)

    if len(parsed) > MAX_HOLIDAY_IMPORT_ROWS:
        raise ValidationError(f"Upload at most {MAX_HOLIDAY_IMPORT_ROWS} holidays in one file.")

    errors: list[HolidayImportRowError] = []
    valid: list[HolidayImportValidRow] = []
    seen: set[tuple[date, uuid.UUID | None]] = set()
    for row_number, record in parsed:
        holiday_date = _parse_date(record.get("holiday_date"))
        name = _cell_text(record.get("name"))
        branch_text = _cell_text(record.get("branch_name"))
        optional = _parse_optional(record.get("is_optional", ""))
        row_errors: list[HolidayImportRowError] = []
        if holiday_date is None:
            row_errors.append(
                HolidayImportRowError(
                    row_number=row_number,
                    field="holiday_date",
                    message="Use a date such as 2026-01-26 or 26-01-2026.",
                )
            )
        if len(name) < 2 or len(name) > 150:
            row_errors.append(
                HolidayImportRowError(
                    row_number=row_number,
                    field="name",
                    message="Enter a holiday name between 2 and 150 characters.",
                )
            )
        if optional is None:
            row_errors.append(
                HolidayImportRowError(
                    row_number=row_number,
                    field="is_optional",
                    message="Use yes or no.",
                )
            )
        branch_id: uuid.UUID | None = None
        if branch_text:
            branch_id = branches_by_name.get(branch_text.casefold())
            if branch_id is None:
                row_errors.append(
                    HolidayImportRowError(
                        row_number=row_number,
                        field="branch_name",
                        message=f"No branch named {branch_text} exists in this workspace.",
                    )
                )
        if holiday_date is not None and not row_errors:
            key = (holiday_date, branch_id)
            if key in seen or key in existing_keys:
                row_errors.append(
                    HolidayImportRowError(
                        row_number=row_number,
                        field="holiday_date",
                        message="This date is already on the holiday list for that branch.",
                    )
                )
            else:
                seen.add(key)
        if row_errors:
            errors.extend(row_errors)
            continue
        assert holiday_date is not None
        assert optional is not None
        valid.append(
            HolidayImportValidRow(
                holiday_date=holiday_date,
                name=name,
                branch_id=branch_id,
                branch_name=branch_text or None,
                is_optional=optional,
            )
        )
    return HolidayImportPreviewResponse(
        total_rows=len(parsed),
        valid_count=len(valid),
        error_count=len(errors),
        errors=errors,
        valid_rows=valid,
    )
