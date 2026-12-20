from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, text

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

TENANT_SCHEMA = context.get_x_argument(as_dictionary=True).get("tenant_schema", "tenant_demo")


def get_url() -> str:
    return os.environ.get(
        "DATABASE_URL",
        "postgresql://bidding:bidding@localhost:5432/bidding",
    )


def run_migrations_offline() -> None:
    url = get_url()
    context.configure(
        url=url,
        target_metadata=None,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        version_table_schema=TENANT_SCHEMA,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(get_url(), pool_pre_ping=True)
    with connectable.connect() as connection:
        connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{TENANT_SCHEMA}"'))
        connection.execute(text(f'SET search_path TO "{TENANT_SCHEMA}", bidboard_shared, public'))
        connection.commit()
        context.configure(
            connection=connection,
            target_metadata=None,
            version_table_schema=TENANT_SCHEMA,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()