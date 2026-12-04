import os
from logging.config import fileConfig
from pathlib import Path

from alembic import context

import dbased.models  # noqa: F401  (registers models on Base.metadata)
from dbased.db import DATABASE_FILENAME, Base, create_db_engine, default_data_dir

config = context.config

# Only set up logging when run from the alembic CLI; the server keeps uvicorn's logging.
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def data_dir() -> Path:
    """Database location for CLI runs: $DBASED_DATA_DIR, or the server default ($cwd/data)."""
    return Path(os.environ.get("DBASED_DATA_DIR", default_data_dir()))


def run_migrations_offline() -> None:
    context.configure(
        url=f"sqlite:///{data_dir() / DATABASE_FILENAME}",
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_with_connection(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,
        # dbased.db.migrate() passes a callback to log each applied revision.
        on_version_apply=config.attributes.get("on_version_apply"),
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    # dbased.db.migrate() passes its own connection; the alembic CLI does not.
    connection = config.attributes.get("connection")
    if connection is not None:
        run_with_connection(connection)
        return

    engine = create_db_engine(data_dir())
    try:
        with engine.connect() as connection:
            run_with_connection(connection)
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
