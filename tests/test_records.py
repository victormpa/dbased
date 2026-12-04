import logging
import sqlite3

import pytest
from fastapi.testclient import TestClient

from dbased import records
from dbased.db import DATA_DATABASE_FILENAME, DataSessionLocal, SessionLocal
from dbased.models import Collection, CollectionField, CollectionType, FieldType
from dbased.server import app

FIELDS = [
    {"name": "title", "type": "string"},
    {"name": "views", "type": "number"},
    {"name": "draft", "type": "boolean"},
    {"name": "published_on", "type": "date"},
    {"name": "status", "type": "enum", "options": ["a", "b"]},
]


@pytest.fixture
def data(tmp_path):
    """Query data.sqlite directly."""

    def query(sql, *params):
        with sqlite3.connect(tmp_path / DATA_DATABASE_FILENAME) as conn:
            return conn.execute(sql, params).fetchall()

    return query


def tables(data):
    return {name for (name,) in data("SELECT name FROM sqlite_master WHERE type = 'table'")}


def columns(data, table):
    return {name: type_ for _, name, type_, *_ in data(f'PRAGMA table_info("{table}")')}


def create(client, headers, name="posts", type="records", fields=FIELDS):
    response = client.post("/_/collections", json={"name": name, "type": type, "fields": fields}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def patch(client, headers, collection, **body):
    return client.patch(f"/_/collections/{collection['id']}", json=body, headers=headers)


def put(client, headers, collection, **body):
    body = {"name": collection["name"], "type": collection["type"]} | body
    return client.put(f"/_/collections/{collection['id']}", json=body, headers=headers)


def field_list(collection, **renames):
    """The collection's fields as a PATCH payload, with `old=new` renames applied."""
    return [
        {"id": f["id"], "name": renames.get(f["name"], f["name"]), "type": f["type"], "options": f["options"]}
        for f in collection["fields"]
    ]


def test_create_records_table(client, admin_headers, data):
    create(client, admin_headers)

    assert columns(data, "posts") == {
        "id": "VARCHAR(22)",
        "created_at": "TEXT",
        "updated_at": "TEXT",
        "title": "TEXT",
        "views": "NUMERIC",
        "draft": "INTEGER",
        "published_on": "TEXT",
        "status": "TEXT",
    }


def test_documents_collection_has_no_table(client, admin_headers, data):
    create(client, admin_headers, name="notes", type="documents")

    assert "notes" not in tables(data)


def test_delete_drops_table(client, admin_headers, data):
    collection = create(client, admin_headers)

    client.delete(f"/_/collections/{collection['id']}", headers=admin_headers)

    assert "posts" not in tables(data)


def test_rename_table_keeps_rows(client, admin_headers, data):
    collection = create(client, admin_headers)
    data("INSERT INTO posts (id, created_at, updated_at, title) VALUES ('r1', 'now', 'now', 'Hello')")

    assert patch(client, admin_headers, collection, name="articles").status_code == 200

    assert "posts" not in tables(data)
    assert data("SELECT title FROM articles") == [("Hello",)]


def test_rename_column_keeps_values(client, admin_headers, data):
    collection = create(client, admin_headers)
    data("INSERT INTO posts (id, created_at, updated_at, title) VALUES ('r1', 'now', 'now', 'Hello')")

    response = patch(client, admin_headers, collection, fields=field_list(collection, title="headline"))

    assert response.status_code == 200
    assert "title" not in columns(data, "posts")
    assert data("SELECT headline FROM posts") == [("Hello",)]


def test_swap_column_names(client, admin_headers, data):
    collection = create(
        client, admin_headers, fields=[{"name": "a", "type": "string"}, {"name": "b", "type": "string"}]
    )
    data("INSERT INTO posts (id, created_at, updated_at, a, b) VALUES ('r1', 'now', 'now', 'was a', 'was b')")

    response = patch(client, admin_headers, collection, fields=field_list(collection, a="b", b="a"))

    assert response.status_code == 200
    assert data("SELECT a, b FROM posts") == [("was b", "was a")]


def test_add_and_drop_columns(client, admin_headers, data):
    collection = create(client, admin_headers)
    kept = [f for f in field_list(collection) if f["name"] != "views"]
    # `title` is dropped and a new `title` added in the same request.
    kept = [f for f in kept if f["name"] != "title"]

    response = put(
        client,
        admin_headers,
        collection,
        fields=kept + [{"name": "title", "type": "number"}, {"name": "rating", "type": "number"}],
    )

    assert response.status_code == 200
    cols = columns(data, "posts")
    assert "views" not in cols
    assert cols["title"] == "NUMERIC"
    assert cols["rating"] == "NUMERIC"


def test_type_changes_rejected(client, admin_headers, data):
    collection = create(client, admin_headers)
    before = columns(data, "posts")
    fields = field_list(collection)
    fields[0]["type"] = "boolean" if fields[0]["type"] != "boolean" else "string"
    fields[0]["options"] = None

    response = patch(client, admin_headers, collection, fields=fields)
    assert response.status_code == 422
    assert response.json() == {"detail": "field types can't be changed"}

    response = patch(client, admin_headers, collection, type="documents")
    assert response.status_code == 422
    assert response.json() == {"detail": "collection type can't be changed"}

    assert columns(data, "posts") == before


@pytest.mark.parametrize("name", ["Posts", "POSTS"])
def test_case_only_name_clash(client, admin_headers, name):
    create(client, admin_headers)
    other = create(client, admin_headers, name="other")

    body = {"name": name, "type": "records", "fields": []}
    assert client.post("/_/collections", json=body, headers=admin_headers).status_code == 409
    assert patch(client, admin_headers, other, name=name).status_code == 409


def test_failed_ddl_rolls_back(client, admin_headers, data, monkeypatch):
    collection = create(client, admin_headers)

    def fail(*args):
        raise RuntimeError("boom")

    monkeypatch.setattr(records, "add_column", fail)
    with pytest.raises(RuntimeError):
        patch(
            client,
            admin_headers,
            collection,
            name="articles",
            fields=field_list(collection) + [{"name": "x", "type": "string"}],
        )

    assert "posts" in tables(data)
    assert "articles" not in tables(data)
    assert "x" not in columns(data, "posts")
    assert client.get(f"/_/collections/{collection['id']}", headers=admin_headers).json()["name"] == "posts"


def test_startup_creates_missing_tables(tmp_path, monkeypatch, data):
    monkeypatch.setattr(app.state, "data_dir", tmp_path, raising=False)
    with TestClient(app):
        with SessionLocal() as db:
            db.add(
                Collection(
                    name="legacy",
                    type=CollectionType.RECORDS,
                    fields=[CollectionField(name="title", type=FieldType.STRING)],
                )
            )
            db.commit()
        assert "legacy" not in tables(data)

    with TestClient(app):
        assert set(columns(data, "legacy")) == {"id", "created_at", "updated_at", "title"}


def test_sync_skips_unbuildable_collection(client, admin_headers, data, caplog):
    with SessionLocal() as db:
        # A field named `id` predates the reserved-name check and clashes with the system column.
        bad = Collection(
            name="bad", type=CollectionType.RECORDS, fields=[CollectionField(name="id", type=FieldType.STRING)]
        )
        db.add_all([bad, Collection(name="good", type=CollectionType.RECORDS)])
        db.commit()

    with caplog.at_level(logging.ERROR, logger="dbased.records"), SessionLocal() as db, DataSessionLocal() as data_db:
        records.sync(db, data_db)
        data_db.commit()

    assert "good" in tables(data)
    assert "bad" not in tables(data)
    assert any("Couldn't create table bad" in r.getMessage() for r in caplog.records)
    assert client.delete(f"/_/collections/{bad.id}", headers=admin_headers).status_code == 204


def test_patch_adds_and_drops_columns(client, admin_headers, data):
    collection = create(client, admin_headers)
    before = columns(data, "posts")

    response = patch(client, admin_headers, collection, fields=[{"name": "rating", "type": "number"}])
    assert response.status_code == 200
    assert columns(data, "posts") == before | {"rating": "NUMERIC"}

    response = patch(client, admin_headers, collection, **{"fields-": [{"name": "rating"}, {"name": "views"}]})
    assert response.status_code == 200
    assert columns(data, "posts") == {k: v for k, v in before.items() if k != "views"}


def test_patch_drop_and_recreate_changes_column_type(client, admin_headers, data):
    collection = create(client, admin_headers)
    data("INSERT INTO posts (id, created_at, updated_at, views) VALUES ('r1', 'now', 'now', 3)")

    response = patch(
        client,
        admin_headers,
        collection,
        **{"fields-": [{"name": "views"}], "fields": [{"name": "views", "type": "string"}]},
    )

    assert response.status_code == 200
    assert columns(data, "posts")["views"] == "TEXT"
    assert data("SELECT views FROM posts") == [(None,)]
