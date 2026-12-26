"""Identity lookups that remain safe after FORCE RLS on the identities table."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.identity.models import Identity


async def load_identity_by_email(session: AsyncSession, email: str) -> Identity | None:
    """Load an identity by email, including accounts that belong to another tenant."""
    normalized = email.strip().lower()
    dialect = getattr(getattr(session, "bind", None), "dialect", None)
    if dialect is None or dialect.name == "postgresql":
        found = await session.execute(
            text("SELECT app.find_identity_id_by_email(:email)"),
            {"email": normalized},
        )
        identity_id = found.scalar_one_or_none()
        if identity_id is None:
            return None
        await session.execute(
            text("SELECT set_config('app.identity_link_id', :iid, true)"),
            {"iid": str(identity_id)},
        )
        return (
            await session.execute(
                select(Identity).where(
                    Identity.id == uuid.UUID(str(identity_id)),
                    Identity.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
    return (
        await session.execute(
            select(Identity).where(
                func.lower(Identity.email) == normalized,
                Identity.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
