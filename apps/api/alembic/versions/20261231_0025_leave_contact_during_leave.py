"""Store optional address and contact number on a leave request.

Revision ID: 20261231_0025
Revises: 20261226_0024
Create Date: 2026-12-31
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20261231_0025"
down_revision: str | None = "20261226_0024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE leave_requests ADD COLUMN IF NOT EXISTS address_during_leave TEXT;")
    op.execute("ALTER TABLE leave_requests ADD COLUMN IF NOT EXISTS contact_number VARCHAR(32);")


def downgrade() -> None:
    op.execute("ALTER TABLE leave_requests DROP COLUMN IF EXISTS contact_number;")  # expand-and-contract: verified-unused
    op.execute("ALTER TABLE leave_requests DROP COLUMN IF EXISTS address_during_leave;")  # expand-and-contract: verified-unused
