"""Bounded upload reads and spreadsheet magic-byte checks."""

from __future__ import annotations

from fastapi import UploadFile

from src.core.exceptions import ValidationError

MAX_IMPORT_BYTES = 5 * 1024 * 1024
_XLSX_MAGIC = b"PK\x03\x04"
_XLS_MAGIC = b"\xd0\xcf\x11\xe0"


async def read_upload_limited(file: UploadFile, *, max_bytes: int = MAX_IMPORT_BYTES) -> bytes:
    """Read an upload without accepting unbounded request bodies."""
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValidationError(
            "Uploaded file exceeds the 5 MB limit.",
            code="UPLOAD_TOO_LARGE",
        )
    if not data:
        raise ValidationError("Uploaded file is empty.", code="UPLOAD_EMPTY")
    return data


def assert_spreadsheet_magic(data: bytes) -> None:
    """Reject files that are not Excel workbooks before parser execution."""
    if data.startswith(_XLSX_MAGIC) or data.startswith(_XLS_MAGIC):
        return
    raise ValidationError(
        "Upload must be an Excel workbook.",
        code="UPLOAD_INVALID_TYPE",
    )
