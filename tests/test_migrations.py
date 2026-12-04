import logging
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect

import dbased.models  # noqa: F401  (registers models on Base.metadata)
from dbased.db import MIGRATIONS_DIR, Base, create_db_engine, migrate

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def engine(tmp_path):
    engine = create_db_engine(tmp_path)
    yield engine
    engine.dispose()


def current_revision(engine):
    with engine.connect() as connection:
        return MigrationContext.configure(connection).get_current_revision()


def test_migrate_upgrades_to_head(engine):
    migrate(engine)

    assert {
        "users",
        "user_sessions",
        "admins",
        "admin_sessions",
        "collections",
        "collection_fields",
        "alembic_version",
    } <= set(inspect(engine).get_table_names())
    assert current_revision(engine) == ScriptDirectory(str(MIGRATIONS_DIR)).get_current_head()


def test_migrate_is_idempotent(engine):
    migrate(engine)
    migrate(engine)

    assert current_revision(engine) == ScriptDirectory(str(MIGRATIONS_DIR)).get_current_head()


def test_models_match_migrations(engine):
    migrate(engine)

    with engine.connect() as connection:
        diff = compare_metadata(MigrationContext.configure(connection), Base.metadata)

    assert diff == [], "models changed without a migration; run `make migration m=...`"


def test_downgrade_to_base(engine):
    migrate(engine)

    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "base")

    assert not {"users", "user_sessions", "admins", "admin_sessions", "collections", "collection_fields"} & set(
        inspect(engine).get_table_names()
    )
    assert current_revision(engine) is None


def test_cli_uses_dbased_data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("DBASED_DATA_DIR", str(tmp_path))
    config = Config(str(ROOT / "alembic.ini"))

    command.upgrade(config, "head")

    engine = create_db_engine(tmp_path)
    assert "users" in inspect(engine).get_table_names()
    engine.dispose()


def test_offline_sql(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DBASED_DATA_DIR", str(tmp_path))

    command.upgrade(Config(str(ROOT / "alembic.ini")), "head", sql=True)

    assert "CREATE TABLE users" in capsys.readouterr().out


def dbased_messages(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "dbased.db"]


def test_migrate_logs_progress(engine, caplog):
    head = ScriptDirectory(str(MIGRATIONS_DIR)).get_current_head()

    with caplog.at_level(logging.INFO, logger="dbased.db"):
        migrate(engine)
    messages = dbased_messages(caplog)
    assert messages[0].startswith("Running database migrations on ")
    assert any(m.startswith("Applied migration ") for m in messages)
    assert messages[-1] == f"Database migrations complete, now at revision {head}."

    caplog.clear()
    with caplog.at_level(logging.INFO, logger="dbased.db"):
        migrate(engine)
    assert dbased_messages(caplog)[-1] == f"Database is up to date at revision {head}."
