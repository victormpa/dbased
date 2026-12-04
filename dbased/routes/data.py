"""Shared pieces of the `/records` and `/documents` routers.

Routes are declared once with a `{collection}` path parameter and resolve it on every request, so
collection changes made through `/_/collections` apply right away.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from dbased import ids, rules
from dbased.db import get_session
from dbased.models import Collection, CollectionType
from dbased.routes.admin.collections import CollectionOut


def resolve_collection(db: Session, ref: str, type_: CollectionType) -> Collection:
    """Find a collection of `type_` by id or, failing that, by name ignoring case; 404 otherwise."""
    query = select(Collection).options(selectinload(Collection.fields))
    collection = db.scalar(query.where(Collection.id == ref)) if ids.is_valid(ref) else None
    if collection is None:
        collection = db.scalar(query.where(func.lower(Collection.name) == ref.lower()))
    if collection is None or collection.type != type_:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="collection not found")
    return collection


def check_rule(collection: Collection, action: str, record: dict | None = None) -> None:
    if not rules.allowed(collection, action, record):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not allowed")


def not_implemented() -> HTTPException:
    return HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="not implemented")


def add_schema_route(router: APIRouter, type_: CollectionType) -> None:
    """`OPTIONS /{collection}` returns the collection's schema from the registry."""

    @router.options("/{collection}", response_model=CollectionOut)
    def collection_schema(collection: str, db: Annotated[Session, Depends(get_session)]):
        found = resolve_collection(db, collection, type_)
        check_rule(found, "schema")
        return found
