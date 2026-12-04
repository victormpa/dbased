import pytest

FIELDS = [
    {"name": "title", "type": "string"},
    {"name": "views", "type": "number"},
    {"name": "draft", "type": "boolean"},
    {"name": "published_on", "type": "date"},
    {"name": "status", "type": "enum", "options": ["draft", "published"]},
]


def field_ids(collection):
    return {f["name"]: f["id"] for f in collection["fields"]}


@pytest.fixture
def posts(client, admin_headers):
    response = client.post(
        "/_/collections", json={"name": "posts", "type": "records", "fields": FIELDS}, headers=admin_headers
    )
    assert response.status_code == 201
    return response.json()


def test_crud_round_trip(client, posts):
    response = client.post(
        "/records/posts",
        json={"title": "Hello", "views": 3, "draft": True, "published_on": "2026-12-04", "status": "draft"},
    )
    assert response.status_code == 201
    record = response.json()
    assert record.keys() == {"id", "created_at", "updated_at", "title", "views", "draft", "published_on", "status"}
    assert record["draft"] is True
    assert record["views"] == 3

    # Addressed by name (any case) or by id.
    assert client.get("/records/Posts").json() == [record]
    assert client.get(f"/records/{posts['id']}/{record['id']}").json() == record

    response = client.put(f"/records/posts/{record['id']}", json={"title": "Bye", "draft": False})
    assert response.status_code == 200
    replaced = response.json()
    assert replaced["title"] == "Bye"
    assert replaced["draft"] is False
    assert replaced["views"] is None
    assert replaced["created_at"] == record["created_at"]
    assert replaced["updated_at"] >= record["updated_at"]

    assert client.delete(f"/records/posts/{record['id']}").status_code == 204
    assert client.get("/records/posts").json() == []
    assert client.get(f"/records/posts/{record['id']}").status_code == 404
    assert client.delete(f"/records/posts/{record['id']}").status_code == 404
    assert client.put(f"/records/posts/{record['id']}", json={}).status_code == 404


def test_list_order(client, posts):
    ids = [client.post("/records/posts", json={"title": str(i)}).json()["id"] for i in range(3)]
    assert [r["id"] for r in client.get("/records/posts").json()] == ids


def test_options_returns_schema(client, admin_headers, posts):
    response = client.options("/records/posts")
    assert response.status_code == 200
    assert response.json() == client.get(f"/_/collections/{posts['id']}", headers=admin_headers).json()


def test_datetime_normalized_to_utc(client, posts):
    record = client.post("/records/posts", json={"published_on": "2026-12-04T10:00:00-03:00"}).json()
    assert record["published_on"] == "2026-12-04T13:00:00+00:00"


@pytest.mark.parametrize(
    "body",
    [
        {"title": 1},
        {"views": "3"},
        {"views": True},
        {"draft": 1},
        {"published_on": "yesterday"},
        {"published_on": "2026-12-04T10:00:00"},
        {"status": "archived"},
        {"unknown": "x"},
        {"id": "CnJiW7RWjLc9sMDtP5efqJa"},
        {"created_at": "2026-12-04"},
    ],
)
def test_rejects_invalid_values(client, posts, body):
    response = client.post("/records/posts", json=body)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", next(iter(body))]


def test_unknown_collection(client, admin_headers, posts):
    client.post("/_/collections", json={"name": "authors", "type": "documents"}, headers=admin_headers)
    for path in ("/records/nope", "/records/authors"):
        assert client.get(path).status_code == 404
        assert client.post(path, json={}).status_code == 404
    for path in ("/records/nope", "/records/authors", "/documents/posts"):
        assert client.options(path).status_code == 404


def test_collection_changes_apply_immediately(client, admin_headers, posts):
    client.post("/records/posts", json={"title": "Hello"})
    response = client.patch(
        f"/_/collections/{posts['id']}",
        json={
            "name": "articles",
            "fields": [
                {"id": field_ids(posts)["title"], "name": "headline", "type": "string"},
                {"name": "score", "type": "number"},
            ],
        },
        headers=admin_headers,
    )
    assert response.status_code == 200

    assert client.get("/records/posts").status_code == 404
    [old] = client.get("/records/articles").json()
    assert old["headline"] == "Hello"
    assert old["score"] is None
    response = client.post("/records/articles", json={"headline": "New", "score": 1.5})
    assert response.status_code == 201
    assert client.post("/records/articles", json={"title": "Old"}).status_code == 422


def test_record_patch_is_stub(client, posts):
    record = client.post("/records/posts", json={}).json()
    assert client.patch(f"/records/posts/{record['id']}", json={}).status_code == 501


def test_documents_stubs(client, admin_headers):
    collection = client.post(
        "/_/collections", json={"name": "authors", "type": "documents", "rules": "true"}, headers=admin_headers
    ).json()
    assert client.options("/documents/authors").json() == collection
    assert client.get("/documents/authors").status_code == 501
    assert client.post("/documents/authors", json={}).status_code == 501
    for method in ("get", "put", "patch", "delete"):
        assert client.request(method.upper(), "/documents/authors/x").status_code == 501
