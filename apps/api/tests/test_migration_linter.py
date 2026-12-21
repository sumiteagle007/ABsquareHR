"""Tests for the Expand-and-Contract Alembic Migration Linter."""

from __future__ import annotations

from pathlib import Path

from scripts.lint_migrations import VERSIONS_DIR, lint_migration_source


def test_sprint1_baseline_migration_passes_linter() -> None:
    migration_files = list(VERSIONS_DIR.glob("*.py"))
    assert len(migration_files) >= 1
    for path in migration_files:
        errors = lint_migration_source(path.read_text(encoding="utf-8"), path.name)
        assert errors == [], f"Unexpected linter errors in {path.name}: {errors}"


def test_linter_catches_unsafe_ddl_operations() -> None:
    bad_migration = '''
from alembic import op
import sqlalchemy as sa

def upgrade() -> None:
    op.create_index("ix_emp_email", "employees", ["email"])
    op.add_column("employees", sa.Column("pan", sa.String(20), nullable=False))
    op.drop_column("employees", "legacy_code")
    op.add_column("employees", sa.Column("salary", sa.Float()))
'''
    errors = lint_migration_source(bad_migration, "bad_migration.py")
    assert len(errors) == 4
    joined = "\n".join(errors)
    assert "postgresql_concurrently=True" in joined
    assert "server_default" in joined
    assert "expand-and-contract: verified-unused" in joined
    assert "Numeric(14, 2)" in joined


def test_linter_allows_verified_drop_and_concurrent_index() -> None:
    good_migration = '''
from alembic import op
import sqlalchemy as sa

def upgrade() -> None:
    op.create_index("ix_emp_email", "employees", ["email"], postgresql_concurrently=True)
    op.add_column("employees", sa.Column("pan", sa.String(20), nullable=False, server_default=""))
    op.drop_column("employees", "legacy_code")  # expand-and-contract: verified-unused
    op.add_column("employees", sa.Column("salary", sa.Numeric(14, 2), nullable=True))
'''
    errors = lint_migration_source(good_migration, Path("good.py").name)
    assert errors == []
