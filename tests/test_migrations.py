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

    assert {"users", "alembic_version"} <= set(inspect(engine).get_table_names())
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

    assert "users" not in inspect(engine).get_table_names()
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
