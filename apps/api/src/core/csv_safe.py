"""Neutralize spreadsheet formula injection in CSV and Excel exports."""

from __future__ import annotations

from collections.abc import Sequence

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def neutralize_csv_cell(value: object) -> str:
    """Prefix formula-like cells so spreadsheet apps treat them as text."""
    text = "" if value is None else str(value)
    if text.startswith(_FORMULA_PREFIXES):
        return f"'{text}"
    return text


def neutralize_csv_row(values: list[object]) -> list[str]:
    return [neutralize_csv_cell(value) for value in values]


def write_csv_row(writer: object, values: Sequence[object]) -> None:
    writer.writerow(neutralize_csv_row(list(values)))  # type: ignore[attr-defined]
