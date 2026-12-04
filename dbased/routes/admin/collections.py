from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Self

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from dbased import records
from dbased.auth import get_current_admin
from dbased.db import get_data_session, get_session, utcnow
from dbased.models import Admin, Collection, CollectionField, CollectionType, FieldType

router = APIRouter()


def _not_sqlite_reserved(name: str) -> str:
    if name.lower().startswith("sqlite_"):
        raise ValueError("names starting with `sqlite_` are reserved")
    return name


# Names become table and column names in data.sqlite, so they're limited to identifiers.
Name = Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$", max_length=64), AfterValidator(_not_sqlite_reserved)]


class FieldIn(BaseModel):
    id: str | None = None
    name: Name
    type: FieldType
    description: str = ""
    options: list[str] | None = None

    @model_validator(mode="after")
    def check_options(self) -> Self:
        if self.name.lower() in records.SYSTEM_COLUMNS:
            raise ValueError(f"`{self.name}` is a reserved field name")
        if self.type == FieldType.ENUM:
            if not self.options:
                raise ValueError("enum fields need a non-empty `options` list")
            if len(set(self.options)) != len(self.options):
                raise ValueError("enum options must be unique")
        elif self.options is not None:
            raise ValueError("`options` is only allowed on enum fields")
        return self


def _check_unique_names(fields: list[FieldIn] | None) -> None:
    # SQLite column names are case-insensitive.
    names = [f.name.lower() for f in fields or []]
    if len(set(names)) != len(names):
        raise ValueError("field names must be unique (ignoring case)")


class CollectionCreate(BaseModel):
    name: Name
    type: CollectionType
    description: str = ""
    rules: str = ""
    fields: list[FieldIn] = []

    @model_validator(mode="after")
    def check_fields(self) -> Self:
        _check_unique_names(self.fields)
        if any(f.id is not None for f in self.fields):
            raise ValueError("new fields can't have an `id`")
        return self


class CollectionPut(BaseModel):
    """A full replacement: omitted fields are deleted and an omitted description becomes empty."""

    name: Name
    type: CollectionType
    description: str = ""
    rules: str = ""
    fields: list[FieldIn] = []

    @model_validator(mode="after")
    def check_fields(self) -> Self:
        _check_unique_names(self.fields)
        return self


class FieldRef(BaseModel):
    """Names a field to remove; `type`, when given, must match as a safety check."""

    id: str | None = None
    name: str | None = None
    type: FieldType | None = None

    @model_validator(mode="after")
    def check_ref(self) -> Self:
        if self.id is None and self.name is None:
            raise ValueError("give the field's `id` or `name`")
        return self


class CollectionPatch(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: Name | None = None
    type: CollectionType | None = None
    description: str | None = None
    rules: str | None = None
    # Created, or updated when they match an existing field by `id` or (ignoring case) by name.
    fields: list[FieldIn] | None = None
    remove: list[FieldRef] | None = Field(None, alias="fields-")

    @model_validator(mode="after")
    def check_fields(self) -> Self:
        _check_unique_names(self.fields)
        return self


class FieldOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    type: FieldType
    description: str
    options: list[str] | None
    created_at: datetime
    updated_at: datetime


class CollectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    type: CollectionType
    description: str
    rules: str
    fields: list[FieldOut]
    created_at: datetime
    updated_at: datetime


def _get_collection(db: Session, collection_id: str) -> Collection:
    collection = db.get(Collection, collection_id)
    if collection is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="collection not found")
    return collection


def _unprocessable(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=detail)


def _name_conflict() -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail="collection name already exists")


def _check_name_free(db: Session, name: str, collection_id: str | None = None) -> None:
    # SQLite table names are case-insensitive, so `Posts` and `posts` would share a table.
    query = select(Collection.id).where(func.lower(Collection.name) == name.lower())
    if collection_id is not None:
        query = query.where(Collection.id != collection_id)
    if db.scalar(query) is not None:
        raise _name_conflict()


def _save(db: Session, data_db: Session, ddl: Callable[[], None] | None = None) -> None:
    """Flush the system changes, apply `ddl` to data.sqlite, then commit both.

    Any error leaves both databases unchanged: the sessions roll back when the request ends.
    """
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise _name_conflict()
    if ddl is not None:
        ddl()
    data_db.commit()
    db.commit()


def _new_field(payload: FieldIn) -> CollectionField:
    return CollectionField(**payload.model_dump(exclude={"id"}))


def _temp_name(field: CollectionField) -> str:
    return f"__rename_{field.id}"


@router.post("/collections", status_code=status.HTTP_201_CREATED, response_model=CollectionOut)
def create_collection(
    payload: CollectionCreate,
    admin: Annotated[Admin, Depends(get_current_admin)],
    db: Annotated[Session, Depends(get_session)],
    data_db: Annotated[Session, Depends(get_data_session)],
):
    _check_name_free(db, payload.name)
    collection = Collection(
        name=payload.name,
        type=payload.type,
        description=payload.description,
        rules=payload.rules,
        fields=[_new_field(f) for f in payload.fields],
    )
    db.add(collection)

    def ddl():
        if collection.type == CollectionType.RECORDS:
            records.create_table(data_db, collection.name, collection.fields)

    _save(db, data_db, ddl)
    # Reload so the fields come back in the relationship's order, as they do on GET.
    db.refresh(collection, ["fields"])
    return collection


@router.get("/collections", response_model=list[CollectionOut])
def list_collections(
    admin: Annotated[Admin, Depends(get_current_admin)],
    db: Annotated[Session, Depends(get_session)],
):
    return db.scalars(select(Collection).options(selectinload(Collection.fields)).order_by(Collection.name)).all()


@router.get("/collections/{collection_id}", response_model=CollectionOut)
def get_collection(
    collection_id: str,
    admin: Annotated[Admin, Depends(get_current_admin)],
    db: Annotated[Session, Depends(get_session)],
):
    return _get_collection(db, collection_id)


def _update(
    db: Session,
    data_db: Session,
    collection: Collection,
    changes: dict,
    *,
    removed: list[CollectionField] = (),
    updates: list[tuple[CollectionField, dict]] = (),
    added: list[FieldIn] = (),
) -> Collection:
    """Apply scalar `changes` and field changes to `collection` and its records table, then save.

    `updates` pairs an existing field with the values to set on it (it may rename the field).
    """
    for key, value in changes.items():
        if value is None:
            raise _unprocessable(f"`{key}` can't be null")
    if changes.get("type", collection.type) != collection.type:
        raise _unprocessable("collection type can't be changed")
    if "name" in changes:
        _check_name_free(db, changes["name"], collection.id)

    touched = [f for f, _ in updates]
    if len({f.id for f in touched}) != len(touched):
        raise _unprocessable("a field can only be updated once per request")
    for field, values in updates:
        if values.get("type", field.type) != field.type:
            raise _unprocessable("field types can't be changed")
    gone = {f.id for f in removed}
    untouched = [f.name for f in collection.fields if f.id not in gone and f not in touched]
    final = untouched + [values.get("name", f.name) for f, values in updates] + [f.name for f in added]
    if len({n.lower() for n in final}) != len(final):
        raise _unprocessable("duplicate field name")

    old_name = collection.name
    removed_names = [f.name for f in removed]
    renamed = [(f, f.name, values["name"]) for f, values in updates if values.get("name", f.name) != f.name]
    new_fields = [_new_field(f) for f in added]

    if removed or updates or added:
        # The unit of work flushes updates before deletes, and a swap (a↔b) collides mid-update, so
        # delete removed fields and park renamed ones on unique temporary names before the final names.
        collection.fields = [f for f in collection.fields if f.id not in gone]
        for field, _, _ in renamed:
            field.name = _temp_name(field)
        db.flush()
        for field, values in updates:
            for key, value in values.items():
                setattr(field, key, value)
        collection.fields.extend(new_fields)
        # `onupdate` only fires when a column on `collections` itself changes.
        collection.updated_at = utcnow()

    for key, value in changes.items():
        setattr(collection, key, value)

    def ddl():
        if collection.type != CollectionType.RECORDS:
            return
        table = collection.name
        if table != old_name:
            records.rename_table(data_db, old_name, table)
        for name in removed_names:
            records.drop_column(data_db, table, name)
        # Same two steps as above, so swapped column names never collide.
        for field, old, _ in renamed:
            records.rename_column(data_db, table, old, _temp_name(field))
        for field, _, new in renamed:
            records.rename_column(data_db, table, _temp_name(field), new)
        for field in new_fields:
            records.add_column(data_db, table, field)

    _save(db, data_db, ddl)
    db.refresh(collection, ["fields"])
    return collection


@router.put("/collections/{collection_id}", response_model=CollectionOut)
def replace_collection(
    collection_id: str,
    payload: CollectionPut,
    admin: Annotated[Admin, Depends(get_current_admin)],
    db: Annotated[Session, Depends(get_session)],
    data_db: Annotated[Session, Depends(get_data_session)],
):
    collection = _get_collection(db, collection_id)
    existing = {f.id: f for f in collection.fields}
    for item in payload.fields:
        if item.id is not None and item.id not in existing:
            raise _unprocessable(f"field {item.id} doesn't belong to this collection")
    kept = {item.id for item in payload.fields}
    return _update(
        db,
        data_db,
        collection,
        payload.model_dump(exclude={"fields"}),
        removed=[f for f in collection.fields if f.id not in kept],
        updates=[(existing[i.id], i.model_dump(exclude={"id"})) for i in payload.fields if i.id is not None],
        added=[i for i in payload.fields if i.id is None],
    )


@router.patch("/collections/{collection_id}", response_model=CollectionOut)
def update_collection(
    collection_id: str,
    payload: CollectionPatch,
    admin: Annotated[Admin, Depends(get_current_admin)],
    db: Annotated[Session, Depends(get_session)],
    data_db: Annotated[Session, Depends(get_data_session)],
):
    collection = _get_collection(db, collection_id)
    by_id = {f.id: f for f in collection.fields}
    by_name = {f.name.lower(): f for f in collection.fields}

    removed: list[CollectionField] = []
    for ref in payload.remove or []:
        field = by_id.get(ref.id) if ref.id is not None else by_name.get(ref.name.lower())
        if field is None or (ref.name is not None and ref.name.lower() != field.name.lower()):
            raise _unprocessable(f"field {ref.id or ref.name} not found")
        if ref.type is not None and ref.type != field.type:
            raise _unprocessable(f"field {field.name} is a {field.type}, not a {ref.type}")
        if field not in removed:
            removed.append(field)
    gone = {f.id for f in removed}

    updates: list[tuple[CollectionField, dict]] = []
    added: list[FieldIn] = []
    for item in payload.fields or []:
        if item.id is not None:
            field = by_id.get(item.id)
            if field is None:
                raise _unprocessable(f"field {item.id} doesn't belong to this collection")
            if field.id in gone:
                raise _unprocessable(f"field {item.id} can't be both updated and removed")
        else:
            # A name that's also being removed means drop and recreate (e.g. to change its type).
            field = by_name.get(item.name.lower())
            if field is None or field.id in gone:
                added.append(item)
                continue
        # Only what was sent: an omitted description keeps its current value.
        updates.append((field, item.model_dump(exclude_unset=True, exclude={"id"})))

    changes = payload.model_dump(exclude_unset=True, exclude={"fields", "remove"})
    return _update(db, data_db, collection, changes, removed=removed, updates=updates, added=added)


@router.delete("/collections/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_collection(
    collection_id: str,
    admin: Annotated[Admin, Depends(get_current_admin)],
    db: Annotated[Session, Depends(get_session)],
    data_db: Annotated[Session, Depends(get_data_session)],
):
    collection = _get_collection(db, collection_id)
    db.delete(collection)

    def ddl():
        if collection.type == CollectionType.RECORDS:
            records.drop_table(data_db, collection.name)

    _save(db, data_db, ddl)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
