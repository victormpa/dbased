"""`/documents` routes. Only the schema route works; the rest are placeholders until documents have storage."""

from fastapi import APIRouter

from dbased.models import CollectionType
from dbased.routes.data import add_schema_route, not_implemented

router = APIRouter(prefix="/documents")
add_schema_route(router, CollectionType.DOCUMENTS)


@router.get("/{collection}")
def list_documents(collection: str):
    raise not_implemented()


@router.post("/{collection}")
def create_document(collection: str):
    raise not_implemented()


@router.get("/{collection}/{document_id}")
def get_document(collection: str, document_id: str):
    raise not_implemented()


@router.put("/{collection}/{document_id}")
def replace_document(collection: str, document_id: str):
    raise not_implemented()


@router.patch("/{collection}/{document_id}")
def update_document(collection: str, document_id: str):
    raise not_implemented()


@router.delete("/{collection}/{document_id}")
def delete_document(collection: str, document_id: str):
    raise not_implemented()
