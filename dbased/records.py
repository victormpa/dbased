"""Schema of `data.sqlite`: one table per `records` collection, kept in step with its fields."""

import logging

from sqlalchemy import inspect, select, text
from sqlalchemy.dialects import sqlite
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, selectinload

from dbased.models import Collection, CollectionField, CollectionType, FieldType

# Every field column is nullable. Enum columns have no CHECK constraint, since SQLite can't alter one
# without rebuilding the table; their values are validated when records are written.
COLUMN_TYPES = {
    FieldType.STRING: "TEXT",
    FieldType.NUMBER: "NUMERIC",
    FieldType.BOOLEAN: "INTEGER",
    FieldType.DATE: "TEXT",
    FieldType.ENUM: "TEXT",
}

# Columns every records table starts with; fields can't use these names.
SYSTEM_COLUMNS = ("id", "created_at", "updated_at")

logger = logging.getLogger(__name__)

_quote = sqlite.dialect().identifier_preparer.quote_identifier


def _execute(data_db: Session, sql: str) -> None:
    data_db.execute(text(sql))


def _column(field: CollectionField) -> str:
    return f"{_quote(field.name)} {COLUMN_TYPES[field.type]}"


def create_table(data_db: Session, name: str, fields: list[CollectionField]) -> None:
    columns = [
        f"{_quote('id')} VARCHAR(22) PRIMARY KEY NOT NULL",
        f"{_quote('created_at')} TEXT NOT NULL",
        f"{_quote('updated_at')} TEXT NOT NULL",
        *(_column(f) for f in fields),
    ]
    _execute(data_db, f"CREATE TABLE {_quote(name)} ({', '.join(columns)})")


def drop_table(data_db: Session, name: str) -> None:
    # IF EXISTS: a collection whose table couldn't be created at startup must still be deletable.
    _execute(data_db, f"DROP TABLE IF EXISTS {_quote(name)}")


def rename_table(data_db: Session, old: str, new: str) -> None:
    _execute(data_db, f"ALTER TABLE {_quote(old)} RENAME TO {_quote(new)}")


def add_column(data_db: Session, table: str, field: CollectionField) -> None:
    _execute(data_db, f"ALTER TABLE {_quote(table)} ADD COLUMN {_column(field)}")


def drop_column(data_db: Session, table: str, name: str) -> None:
    _execute(data_db, f"ALTER TABLE {_quote(table)} DROP COLUMN {_quote(name)}")


def rename_column(data_db: Session, table: str, old: str, new: str) -> None:
    _execute(data_db, f"ALTER TABLE {_quote(table)} RENAME COLUMN {_quote(old)} TO {_quote(new)}")


def sync(db: Session, data_db: Session) -> None:
    """Create the missing table of every records collection. Never drops anything.

    A collection whose table can't be created is logged and skipped, so one bad row can't stop the server.
    """
    existing = {name.lower() for name in inspect(data_db.connection()).get_table_names()}
    collections = db.scalars(
        select(Collection).where(Collection.type == CollectionType.RECORDS).options(selectinload(Collection.fields))
    )
    for collection in collections:
        if collection.name.lower() in existing:
            continue
        try:
            with data_db.begin_nested():
                create_table(data_db, collection.name, collection.fields)
        except DBAPIError as exc:
            logger.error(
                "Couldn't create table %s for records collection %s (%s); fix or delete the collection.",
                collection.name,
                collection.id,
                exc.orig,
            )
        else:
            logger.info("Created table %s for records collection %s.", collection.name, collection.id)
