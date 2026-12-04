"""Schema of `data.sqlite`: one table per `records` collection, kept in step with its fields."""

import logging
from datetime import UTC, date, datetime
from typing import Any

from fastapi.exceptions import RequestValidationError
from pydantic import StrictBool, StrictFloat, StrictInt, StrictStr, TypeAdapter, ValidationError
from sqlalchemy import TableClause, column, delete, insert, inspect, select, table, text, update
from sqlalchemy.dialects import sqlite
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, selectinload

from dbased.db import utcnow
from dbased.ids import new_id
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


# Record values, checked before they're written. Strict, so JSON `1` isn't a boolean and `"1"` isn't a number.
VALUE_TYPES = {
    FieldType.STRING: TypeAdapter(StrictStr),
    FieldType.NUMBER: TypeAdapter(StrictInt | StrictFloat),
    FieldType.BOOLEAN: TypeAdapter(StrictBool),
    FieldType.DATE: TypeAdapter(StrictStr),
    FieldType.ENUM: TypeAdapter(StrictStr),
}


def _table(collection: Collection) -> TableClause:
    return table(
        collection.name, *(column(name) for name in SYSTEM_COLUMNS), *(column(f.name) for f in collection.fields)
    )


def _error(name: str, type_: str, msg: str, value: Any) -> dict:
    return {"type": type_, "loc": ("body", name), "msg": msg, "input": value}


def _check_date(value: str) -> str:
    """Normalize an ISO 8601 date or timezone-aware datetime; datetimes are stored in UTC."""
    if len(value) == 10:
        return date.fromisoformat(value).isoformat()
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("datetimes need a timezone")
    return parsed.astimezone(UTC).isoformat()


def _check_value(field: CollectionField, value: Any) -> tuple[Any, dict | None]:
    """Return the value to store, or an error in FastAPI's validation format."""
    if value is None:
        return None, None
    try:
        value = VALUE_TYPES[field.type].validate_python(value)
    except ValidationError as exc:
        error = exc.errors()[0]
        return None, _error(field.name, error["type"], error["msg"], value)
    if field.type == FieldType.DATE:
        try:
            return _check_date(value), None
        except ValueError as exc:
            return None, _error(
                field.name, "date_parsing", f"Input should be an ISO 8601 date or datetime: {exc}", value
            )
    if field.type == FieldType.ENUM and value not in field.options:
        options = ", ".join(repr(o) for o in field.options)
        return None, _error(field.name, "enum", f"Input should be one of {options}", value)
    return value, None


def validate(collection: Collection, body: dict) -> dict:
    """Check `body` against the collection's fields and return every field's value; omitted ones are null.

    Raises `RequestValidationError`, so the response is FastAPI's usual 422.
    """
    fields = {f.name: f for f in collection.fields}
    values, errors = {}, []
    for name, value in body.items():
        if name not in fields:
            errors.append(_error(name, "extra_forbidden", "Extra inputs are not permitted", value))
    for name, field in fields.items():
        values[name], error = _check_value(field, body.get(name))
        if error is not None:
            errors.append(error)
    if errors:
        raise RequestValidationError(errors)
    return values


def _row_out(collection: Collection, row) -> dict:
    record = dict(row._mapping)
    for field in collection.fields:
        # SQLite stores booleans as 0/1.
        if field.type == FieldType.BOOLEAN and record[field.name] is not None:
            record[field.name] = bool(record[field.name])
    return record


def list_records(data_db: Session, collection: Collection) -> list[dict]:
    records = _table(collection)
    rows = data_db.execute(select(records).order_by(records.c.created_at, records.c.id))
    return [_row_out(collection, row) for row in rows]


def get_record(data_db: Session, collection: Collection, record_id: str) -> dict | None:
    records = _table(collection)
    row = data_db.execute(select(records).where(records.c.id == record_id)).first()
    return None if row is None else _row_out(collection, row)


def insert_record(data_db: Session, collection: Collection, values: dict) -> dict:
    now = utcnow().isoformat()
    record_id = new_id()
    data_db.execute(insert(_table(collection)).values(id=record_id, created_at=now, updated_at=now, **values))
    return get_record(data_db, collection, record_id)


def replace_record(data_db: Session, collection: Collection, record_id: str, values: dict) -> dict | None:
    """Overwrite every field of the record; return None when it doesn't exist."""
    records = _table(collection)
    result = data_db.execute(
        update(records).where(records.c.id == record_id).values(updated_at=utcnow().isoformat(), **values)
    )
    return None if result.rowcount == 0 else get_record(data_db, collection, record_id)


def delete_record(data_db: Session, collection: Collection, record_id: str) -> bool:
    records = _table(collection)
    return data_db.execute(delete(records).where(records.c.id == record_id)).rowcount > 0
