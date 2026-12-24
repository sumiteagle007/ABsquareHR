"""Async Alembic environment with Expand-and-Contract lock safety."""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool, text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from src.ai import models as _ai_models  # noqa: F401
from src.attendance import models as _attendance_models  # noqa: F401
from src.core.config import settings
from src.core.models import Base
from src.employees import models as _employees_models  # noqa: F401
from src.ess import models as _ess_models  # noqa: F401
from src.exits import models as _exits_models  # noqa: F401
from src.expenses import models as _expenses_models  # noqa: F401
from src.identity import models as _identity_models  # noqa: F401
from src.integrations import models as _integrations_models  # noqa: F401
from src.leave import models as _leave_models  # noqa: F401
from src.notifications import models as _notifications_models  # noqa: F401
from src.onboarding import models as _onboarding_models  # noqa: F401
from src.org import models as _org_models  # noqa: F401
from src.payroll import models as _payroll_models  # noqa: F401
from src.performance import models as _performance_models  # noqa: F401
from src.platform import models as _platform_models  # noqa: F401
from src.production import models as _production_models  # noqa: F401
from src.recruitment import models as _recruitment_models  # noqa: F401
from src.workflows import models as _workflows_models  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = settings.migration_database_url
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def _do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        # Lock safety: fail fast rather than queueing live API queries.
        # Keep SET LOCAL inside Alembic's transaction so concurrent index
        # migrations can open an autocommit block.
        connection.execute(text("SET LOCAL lock_timeout = '5s'"))
        connection.execute(text("SET LOCAL statement_timeout = '60s'"))
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations in 'online' mode guarded by a PostgreSQL advisory lock."""
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = settings.migration_database_url
    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.execute(text("SELECT pg_advisory_lock(hashtext('absquarehr_alembic'))"))
        # Session-level advisory locks survive COMMIT. End this transaction so
        # Alembic can own the migration transaction and open autocommit blocks.
        await connection.commit()
        try:
            await connection.run_sync(_do_run_migrations)
            await connection.commit()
        finally:
            await connection.execute(text("SELECT pg_advisory_unlock(hashtext('absquarehr_alembic'))"))
            await connection.commit()

    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
