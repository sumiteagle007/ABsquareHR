"""Record pre-joiner invite email delivery status.

Revision ID: 20261223_0014
Revises: 20261222_0013
Create Date: 2026-12-23
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261223_0014"
down_revision: str | None = "20261222_0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "pre_joiners",
        sa.Column(
            "invite_email_status",
            sa.String(32),
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
    )
    op.add_column("pre_joiners", sa.Column("invite_email_error", sa.Text(), nullable=True))
    op.add_column(
        "pre_joiners",
        sa.Column("invite_sent_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("pre_joiners", "invite_sent_at")  # expand-and-contract: verified-unused
    op.drop_column("pre_joiners", "invite_email_error")  # expand-and-contract: verified-unused
    op.drop_column("pre_joiners", "invite_email_status")  # expand-and-contract: verified-unused
