"""Expand-and-Contract Alembic Migration Linter.

Enforces zero-downtime migration rules in CI:
1. No op.create_index(...) without postgresql_concurrently=True (unless table created in same migration).
2. No raw CREATE INDEX without CONCURRENTLY.
3. No op.drop_column(...) or DROP COLUMN without '# expand-and-contract: verified-unused'.
4. No op.add_column(..., nullable=False) without server_default on existing tables.
5. No sa.Float / DOUBLE PRECISION in migrations (use Numeric/Decimal).
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

VERSIONS_DIR = Path(__file__).resolve().parent.parent / "alembic" / "versions"


def _created_tables_in_upgrade(tree: ast.AST) -> set[str]:
    created: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "upgrade":
            for sub in ast.walk(node):
                if (
                    isinstance(sub, ast.Call)
                    and isinstance(sub.func, ast.Attribute)
                    and sub.func.attr == "create_table"
                    and sub.args
                    and isinstance(sub.args[0], ast.Constant)
                    and isinstance(sub.args[0].value, str)
                ):
                    created.add(sub.args[0].value)
    return created


def lint_migration_source(source: str, filename: str) -> list[str]:
    """Validate a single Alembic migration source string and return list of violations."""
    errors: list[str] = []
    lines = source.splitlines()

    # Check raw SQL patterns
    for idx, line in enumerate(lines, start=1):
        upper = line.upper()
        if re.search(r"\bCREATE\s+(?:UNIQUE\s+)?INDEX\b", upper) and "CONCURRENTLY" not in upper:
            errors.append(
                f"{filename}:{idx}: Raw CREATE INDEX must use CONCURRENTLY."
            )
        if "DROP COLUMN" in upper and "# expand-and-contract: verified-unused" not in line:
            errors.append(
                f"{filename}:{idx}: DROP COLUMN requires '# expand-and-contract: verified-unused' marker."
            )
        if re.search(r"\bDOUBLE\s+PRECISION\b|\bFLOAT\b", upper) and "sa.Float" not in line:
            # Allow comments/docstrings only if not DDL
            if not line.strip().startswith(("#", '"""', "'''")):
                errors.append(
                    f"{filename}:{idx}: Avoid FLOAT/DOUBLE PRECISION in DDL; use Numeric(14, 2)."
                )

    tree = ast.parse(source, filename=filename)
    created_tables = _created_tables_in_upgrade(tree)

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        attr = node.func.attr
        lineno = getattr(node, "lineno", 0)
        line_text = lines[lineno - 1] if 0 < lineno <= len(lines) else ""

        if attr == "Float":
            errors.append(f"{filename}:{lineno}: Use sa.Numeric(14, 2) instead of sa.Float.")

        if attr == "drop_column":
            if "# expand-and-contract: verified-unused" not in line_text:
                errors.append(
                    f"{filename}:{lineno}: op.drop_column requires '# expand-and-contract: verified-unused'."
                )

        if attr == "create_index":
            target_table = (
                node.args[1].value
                if len(node.args) > 1 and isinstance(node.args[1], ast.Constant)
                else None
            )
            has_concurrently = any(
                kw.arg == "postgresql_concurrently"
                and isinstance(kw.value, ast.Constant)
                and kw.value.value is True
                for kw in node.keywords
            )
            if target_table not in created_tables and not has_concurrently:
                errors.append(
                    f"{filename}:{lineno}: op.create_index on existing table '{target_table}' "
                    "must set postgresql_concurrently=True."
                )

        if attr == "add_column":
            # Check inside Column(...) argument for nullable=False without server_default
            for arg in node.args[1:]:
                if isinstance(arg, ast.Call):
                    nullable_kw = next((kw for kw in arg.keywords if kw.arg == "nullable"), None)
                    default_kw = next((kw for kw in arg.keywords if kw.arg == "server_default"), None)
                    if (
                        nullable_kw is not None
                        and isinstance(nullable_kw.value, ast.Constant)
                        and nullable_kw.value.value is False
                        and default_kw is None
                    ):
                        errors.append(
                            f"{filename}:{lineno}: op.add_column with nullable=False on existing table "
                            "must provide server_default (Expand-and-Contract)."
                        )

    return errors


def main() -> int:
    if not VERSIONS_DIR.exists():
        print(f"No migrations directory found at {VERSIONS_DIR}")
        return 1

    migration_files = sorted(VERSIONS_DIR.glob("*.py"))
    if not migration_files:
        print("No migration files found.")
        return 1

    all_errors: list[str] = []
    for path in migration_files:
        all_errors.extend(lint_migration_source(path.read_text(encoding="utf-8"), path.name))

    if all_errors:
        for err in all_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(f"Migration linter passed ({len(migration_files)} file(s) checked).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
