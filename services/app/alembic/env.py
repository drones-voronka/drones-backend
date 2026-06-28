import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.db import MODULE_DB, Base, _dsn

import app.modules.fleet.models  # noqa: F401
import app.modules.routes.models  # noqa: F401
import app.modules.commands.models  # noqa: F401
import app.modules.catalog.models  # noqa: F401
import app.modules.org.models  # noqa: F401
import app.modules.audit.models  # noqa: F401
import app.modules.media.models  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

module = config.config_ini_section
if module not in MODULE_DB:
    raise RuntimeError(f"Запусти alembic с -n <module>; доступны: {sorted(MODULE_DB)}")

role, password, schema = MODULE_DB[module]
target_metadata = Base.metadata


def include_name(name, type_, parent_names):
    if type_ == "schema":
        return name == schema or name is None
    return True


def include_object(obj, name, type_, reflected, compare_to):
    if type_ == "table":
        if name == "alembic_version":
            return False
        if reflected:
            return obj.schema == schema
        return obj.schema in (schema, None)
    return True


def do_run_migrations(connection):
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        version_table="alembic_version",
        version_table_schema=schema,
        include_schemas=True,
        include_name=include_name,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online():
    engine = create_async_engine(
        _dsn(role, password),
        poolclass=pool.NullPool,
        connect_args={"server_settings": {"search_path": "public"}},
    )
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


def run_migrations_offline():
    context.configure(
        url=_dsn(role, password),
        target_metadata=target_metadata,
        version_table="alembic_version",
        version_table_schema=schema,
        include_schemas=True,
        include_name=include_name,
        include_object=include_object,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
