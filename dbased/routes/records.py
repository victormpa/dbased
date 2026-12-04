from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from dbased import records
from dbased.db import get_data_session, get_session
from dbased.models import CollectionType
from dbased.routes.data import add_schema_route, check_rule, not_implemented, resolve_collection

router = APIRouter(prefix="/records")
add_schema_route(router, CollectionType.RECORDS)

RecordBody = Annotated[dict[str, Any], Body()]


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="record not found")


@router.get("/{collection}")
def list_records(
    collection: str,
    db: Annotated[Session, Depends(get_session)],
    data_db: Annotated[Session, Depends(get_data_session)],
):
    found = resolve_collection(db, collection, CollectionType.RECORDS)
    check_rule(found, "list")
    return records.list_records(data_db, found)


@router.post("/{collection}", status_code=status.HTTP_201_CREATED)
def create_record(
    collection: str,
    body: RecordBody,
    db: Annotated[Session, Depends(get_session)],
    data_db: Annotated[Session, Depends(get_data_session)],
):
    found = resolve_collection(db, collection, CollectionType.RECORDS)
    values = records.validate(found, body)
    check_rule(found, "create", values)
    record = records.insert_record(data_db, found, values)
    data_db.commit()
    return record


@router.get("/{collection}/{record_id}")
def get_record(
    collection: str,
    record_id: str,
    db: Annotated[Session, Depends(get_session)],
    data_db: Annotated[Session, Depends(get_data_session)],
):
    found = resolve_collection(db, collection, CollectionType.RECORDS)
    record = records.get_record(data_db, found, record_id)
    if record is None:
        raise _not_found()
    check_rule(found, "view", record)
    return record


@router.put("/{collection}/{record_id}")
def replace_record(
    collection: str,
    record_id: str,
    body: RecordBody,
    db: Annotated[Session, Depends(get_session)],
    data_db: Annotated[Session, Depends(get_data_session)],
):
    """A full replacement: omitted fields become null."""
    found = resolve_collection(db, collection, CollectionType.RECORDS)
    values = records.validate(found, body)
    check_rule(found, "update", values)
    record = records.replace_record(data_db, found, record_id, values)
    if record is None:
        raise _not_found()
    data_db.commit()
    return record


@router.patch("/{collection}/{record_id}")
def update_record(collection: str, record_id: str):
    raise not_implemented()


@router.delete("/{collection}/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_record(
    collection: str,
    record_id: str,
    db: Annotated[Session, Depends(get_session)],
    data_db: Annotated[Session, Depends(get_data_session)],
):
    found = resolve_collection(db, collection, CollectionType.RECORDS)
    check_rule(found, "delete")
    if not records.delete_record(data_db, found, record_id):
        raise _not_found()
    data_db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
