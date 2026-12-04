from datetime import datetime
from typing import Annotated, Self

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from dbased.auth import get_current_admin
from dbased.db import get_session, utcnow
from dbased.models import Admin, Collection, CollectionField, CollectionType, FieldType

router = APIRouter()

# Names will become table and column names, so they're limited to identifiers.
Name = Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$", max_length=64)]


class FieldIn(BaseModel):
    id: str | None = None
    name: Name
    type: FieldType
    description: str = ""
    options: list[str] | None = None

    @model_validator(mode="after")
    def check_options(self) -> Self:
        if self.type == FieldType.ENUM:
            if not self.options:
                raise ValueError("enum fields need a non-empty `options` list")
            if len(set(self.options)) != len(self.options):
                raise ValueError("enum options must be unique")
        elif self.options is not None:
            raise ValueError("`options` is only allowed on enum fields")
        return self


def _check_unique_names(fields: list[FieldIn] | None) -> None:
    names = [f.name for f in fields or []]
    if len(set(names)) != len(names):
        raise ValueError("field names must be unique")


class CollectionCreate(BaseModel):
    name: Name
    type: CollectionType
    description: str = ""
    fields: list[FieldIn] = []

    @model_validator(mode="after")
    def check_fields(self) -> Self:
        _check_unique_names(self.fields)
        if any(f.id is not None for f in self.fields):
            raise ValueError("new fields can't have an `id`")
        return self


class CollectionUpdate(BaseModel):
    name: Name | None = None
    type: CollectionType | None = None
    description: str | None = None
    fields: list[FieldIn] | None = None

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
    fields: list[FieldOut]
    created_at: datetime
    updated_at: datetime


def _get_collection(db: Session, collection_id: str) -> Collection:
    collection = db.get(Collection, collection_id)
    if collection is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="collection not found")
    return collection


def _save(db: Session, collection: Collection) -> Collection:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="collection name already exists")
    # Reload so the fields come back in the relationship's order, as they do on GET.
    db.refresh(collection, ["fields"])
    return collection


def _new_field(payload: FieldIn) -> CollectionField:
    return CollectionField(**payload.model_dump(exclude={"id"}))


@router.post("/collections", status_code=status.HTTP_201_CREATED, response_model=CollectionOut)
def create_collection(
    payload: CollectionCreate,
    admin: Annotated[Admin, Depends(get_current_admin)],
    db: Annotated[Session, Depends(get_session)],
):
    collection = Collection(
        name=payload.name,
        type=payload.type,
        description=payload.description,
        fields=[_new_field(f) for f in payload.fields],
    )
    db.add(collection)
    return _save(db, collection)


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


@router.patch("/collections/{collection_id}", response_model=CollectionOut)
def update_collection(
    collection_id: str,
    payload: CollectionUpdate,
    admin: Annotated[Admin, Depends(get_current_admin)],
    db: Annotated[Session, Depends(get_session)],
):
    collection = _get_collection(db, collection_id)
    changes = payload.model_dump(exclude_unset=True, exclude={"fields"})
    for key, value in changes.items():
        if value is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"`{key}` can't be null")
        setattr(collection, key, value)

    if payload.fields is not None:
        existing = {f.id: f for f in collection.fields}
        for item in payload.fields:
            if item.id is not None and item.id not in existing:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"field {item.id} doesn't belong to this collection",
                )
        # The unit of work flushes inserts and updates before deletes, so drop removed fields first;
        # otherwise reusing a removed field's name would trip the unique constraint.
        kept = {item.id for item in payload.fields}
        collection.fields = [f for f in collection.fields if f.id in kept]
        db.flush()
        fields = []
        for item in payload.fields:
            if item.id is None:
                fields.append(_new_field(item))
                continue
            field = existing[item.id]
            for key, value in item.model_dump(exclude={"id"}).items():
                setattr(field, key, value)
            fields.append(field)
        collection.fields = fields
        # `onupdate` only fires when a column on `collections` itself changes.
        collection.updated_at = utcnow()

    return _save(db, collection)


@router.delete("/collections/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_collection(
    collection_id: str,
    admin: Annotated[Admin, Depends(get_current_admin)],
    db: Annotated[Session, Depends(get_session)],
):
    db.delete(_get_collection(db, collection_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
