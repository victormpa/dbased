import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import DateTime, Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import TypeDecorator

DATABASE_FILENAME = "system.sqlite"
# Holds one table per `records` collection; its schema comes from the collections, not Alembic.
DATA_DATABASE_FILENAME = "data.sqlite"
MIGRATIONS_DIR = Path(__file__).parent / "migrations"

SessionLocal = sessionmaker(expire_on_commit=False)
DataSessionLocal = sessionmaker(expire_on_commit=False)

logger = logging.getLogger(__name__)


def utcnow() -> datetime:
    return datetime.now(UTC)


class UTCDateTime(TypeDecorator):
    """Timezone-aware datetime stored as naive UTC (SQLite has no timezone support)."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("naive datetimes are not allowed; use a timezone-aware datetime")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC)


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UTCDateTime}


def default_data_dir() -> Path:
    return Path.cwd() / "data"


def create_db_engine(data_dir: Path, filename: str = DATABASE_FILENAME) -> Engine:
    data_dir.mkdir(parents=True, exist_ok=True)
    return create_engine(f"sqlite:///{data_dir / filename}")


def create_data_engine(data_dir: Path) -> Engine:
    """Engine for `data.sqlite`, where DDL runs inside transactions."""
    engine = create_db_engine(data_dir, DATA_DATABASE_FILENAME)

    # Python's sqlite3 auto-commits DDL; take over BEGIN so CREATE/ALTER can be rolled back.
    @event.listens_for(engine, "connect")
    def do_connect(dbapi_connection, connection_record):
        dbapi_connection.isolation_level = None

    @event.listens_for(engine, "begin")
    def do_begin(conn):
        conn.exec_driver_sql("BEGIN")

    return engine


def migrate(engine: Engine) -> None:
    """Upgrade the database to the latest Alembic revision."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    applied = []

    def on_version_apply(ctx, step, heads, run_args) -> None:
        logger.info("Applied migration %s (%s).", step.up_revision_id, step.up_revision.doc)
        applied.append(step.up_revision_id)

    logger.info("Running database migrations on %s", engine.url.database)
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        config.attributes["on_version_apply"] = on_version_apply
        command.upgrade(config, "head")
        revision = MigrationContext.configure(connection).get_current_revision()

    if applied:
        logger.info("Database migrations complete, now at revision %s.", revision)
    else:
        logger.info("Database is up to date at revision %s.", revision)


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


def get_data_session() -> Iterator[Session]:
    with DataSessionLocal() as session:
        yield session
