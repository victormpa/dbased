import pytest

PAYLOAD = {
    "name": "posts",
    "type": "records",
    "description": "Blog posts",
    "fields": [
        {"name": "title", "type": "string"},
        {"name": "status", "type": "enum", "options": ["draft", "published"], "description": "Workflow state"},
    ],
}


def create(client, headers, **changes):
    return client.post("/_/collections", json=PAYLOAD | changes, headers=headers)


def by_name(fields):
    return {f["name"]: f for f in fields}


def test_create_list_get(client, admin_headers):
    response = create(client, admin_headers)

    assert response.status_code == 201
    created = response.json()
    assert created.keys() == {"id", "name", "type", "description", "rules", "fields", "created_at", "updated_at"}
    assert created["name"] == "posts"
    assert created["rules"] == ""
    assert created["type"] == "records"
    fields = by_name(created["fields"])
    assert fields["status"]["options"] == ["draft", "published"]
    assert fields["status"]["description"] == "Workflow state"
    assert fields["title"]["options"] is None
    assert fields["title"]["description"] == ""

    create(client, admin_headers, name="authors", type="documents", fields=[])
    listed = client.get("/_/collections", headers=admin_headers).json()
    assert [c["name"] for c in listed] == ["authors", "posts"]

    response = client.get(f"/_/collections/{created['id']}", headers=admin_headers)
    assert response.status_code == 200
    assert response.json() == created


@pytest.mark.parametrize(
    "field",
    [
        {"name": "status", "type": "enum"},
        {"name": "status", "type": "enum", "options": []},
        {"name": "status", "type": "enum", "options": ["a", "a"]},
        {"name": "title", "type": "string", "options": ["a"]},
        {"name": "title", "type": "text"},
        {"name": "1title", "type": "string"},
        {"name": "has space", "type": "string"},
        {"name": "id", "type": "string"},
        {"name": "Created_At", "type": "date"},
        {"name": "sqlite_x", "type": "string"},
    ],
)
def test_create_rejects_invalid_field(client, admin_headers, field):
    assert create(client, admin_headers, fields=[field]).status_code == 422


@pytest.mark.parametrize(
    "changes",
    [
        {"name": "my-posts"},
        {"name": "x" * 65},
        {"type": "tables"},
        {"name": "SQLite_master"},
        {"fields": [{"name": "title", "type": "string"}, {"name": "title", "type": "number"}]},
        {"fields": [{"name": "title", "type": "string"}, {"name": "Title", "type": "number"}]},
        {"fields": [{"id": "CnJiW7RWjLc9sMDtP5efqJ", "name": "title", "type": "string"}]},
    ],
)
def test_create_rejects_invalid_collection(client, admin_headers, changes):
    assert create(client, admin_headers, **changes).status_code == 422


def test_create_duplicate_name(client, admin_headers):
    create(client, admin_headers)

    response = create(client, admin_headers)

    assert response.status_code == 409
    assert response.json() == {"detail": "collection name already exists"}


def test_patch_scalars_keeps_fields(client, admin_headers):
    created = create(client, admin_headers).json()

    response = client.patch(
        f"/_/collections/{created['id']}",
        json={"description": "Updated", "type": "records", "rules": "true"},
        headers=admin_headers,
    )

    assert response.status_code == 200
    updated = response.json()
    assert updated["description"] == "Updated"
    assert updated["rules"] == "true"
    assert updated["type"] == "records"
    assert updated["name"] == "posts"
    assert updated["fields"] == created["fields"]
    assert updated["updated_at"] > created["updated_at"]


def test_patch_null_is_rejected(client, admin_headers):
    created = create(client, admin_headers).json()

    response = client.patch(f"/_/collections/{created['id']}", json={"name": None}, headers=admin_headers)

    assert response.status_code == 422


def test_put_replaces_fields(client, admin_headers):
    created = create(client, admin_headers).json()
    title = by_name(created["fields"])["title"]

    response = client.put(
        f"/_/collections/{created['id']}",
        json={
            "name": "posts",
            "type": "records",
            "fields": [
                {"id": title["id"], "name": "headline", "type": "string", "description": "Renamed"},
                # Reuses the name of the field being removed.
                {"name": "status", "type": "boolean"},
            ],
        },
        headers=admin_headers,
    )

    assert response.status_code == 200
    updated = response.json()
    fields = by_name(updated["fields"])
    assert fields.keys() == {"headline", "status"}
    assert fields["headline"]["id"] == title["id"]
    assert fields["headline"]["description"] == "Renamed"
    assert fields["headline"]["created_at"] == title["created_at"]
    assert fields["status"]["type"] == "boolean"
    assert fields["status"]["id"] != by_name(created["fields"])["status"]["id"]
    assert updated["updated_at"] > created["updated_at"]
    assert client.get(f"/_/collections/{created['id']}", headers=admin_headers).json() == updated


def test_put_swaps_field_names(client, admin_headers):
    created = create(client, admin_headers, fields=[{"name": "a", "type": "string"}, {"name": "b", "type": "number"}])
    a, b = by_name(created.json()["fields"]).values()

    response = client.put(
        f"/_/collections/{created.json()['id']}",
        json={
            "name": "posts",
            "type": "records",
            "fields": [{"id": a["id"], "name": "b", "type": "string"}, {"id": b["id"], "name": "a", "type": "number"}],
        },
        headers=admin_headers,
    )

    assert response.status_code == 200
    fields = by_name(response.json()["fields"])
    assert (fields["a"]["id"], fields["b"]["id"]) == (b["id"], a["id"])


@pytest.mark.parametrize("method", ["put", "patch"])
def test_rejects_foreign_field_id(client, admin_headers, method):
    posts = create(client, admin_headers).json()
    other = create(client, admin_headers, name="authors").json()
    foreign = other["fields"][0]

    response = client.request(
        method,
        f"/_/collections/{posts['id']}",
        json={"name": "posts", "type": "records", "fields": [{"id": foreign["id"], "name": "title", "type": "string"}]},
        headers=admin_headers,
    )

    assert response.status_code == 422
    assert client.get(f"/_/collections/{posts['id']}", headers=admin_headers).json() == posts


def test_put_resets_omitted_description(client, admin_headers):
    created = create(client, admin_headers).json()

    response = client.put(
        f"/_/collections/{created['id']}", json={"name": "posts", "type": "records"}, headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["description"] == ""
    assert response.json()["fields"] == []


def test_put_requires_name_and_type(client, admin_headers):
    created = create(client, admin_headers).json()

    response = client.put(f"/_/collections/{created['id']}", json={"description": "x"}, headers=admin_headers)

    assert response.status_code == 422


def patch(client, headers, collection, body):
    return client.patch(f"/_/collections/{collection['id']}", json=body, headers=headers)


def test_patch_upserts_by_name(client, admin_headers):
    created = create(client, admin_headers).json()
    before = by_name(created["fields"])

    response = patch(
        client,
        admin_headers,
        created,
        {
            "fields": [
                {"name": "TITLE", "type": "string", "description": "Shown on cards"},
                {"name": "body", "type": "string"},
            ]
        },
    )

    assert response.status_code == 200
    fields = by_name(response.json()["fields"])
    assert fields.keys() == {"TITLE", "body", "status"}
    assert fields["TITLE"]["id"] == before["title"]["id"]
    assert fields["TITLE"]["description"] == "Shown on cards"
    assert fields["status"] == before["status"]


def test_patch_upsert_keeps_omitted_description(client, admin_headers):
    created = create(client, admin_headers).json()

    response = patch(client, admin_headers, created, {"fields": [{"name": "status", "type": "enum", "options": ["x"]}]})

    status = by_name(response.json()["fields"])["status"]
    assert status["description"] == "Workflow state"
    assert status["options"] == ["x"]


def test_patch_upsert_by_id_renames(client, admin_headers):
    created = create(client, admin_headers).json()
    title = by_name(created["fields"])["title"]

    response = patch(
        client, admin_headers, created, {"fields": [{"id": title["id"], "name": "headline", "type": "string"}]}
    )

    fields = by_name(response.json()["fields"])
    assert fields.keys() == {"headline", "status"}
    assert fields["headline"]["id"] == title["id"]


@pytest.mark.parametrize(
    "ref", [{"name": "title"}, {"name": "Title", "type": "string"}, "id"], ids=["name", "name+type", "id"]
)
def test_patch_removes_fields(client, admin_headers, ref):
    created = create(client, admin_headers).json()
    if ref == "id":
        ref = {"id": by_name(created["fields"])["title"]["id"]}

    response = patch(client, admin_headers, created, {"fields-": [ref]})

    assert response.status_code == 200
    assert [f["name"] for f in response.json()["fields"]] == ["status"]


def test_patch_drop_and_recreate_changes_type(client, admin_headers):
    created = create(client, admin_headers).json()

    response = patch(
        client,
        admin_headers,
        created,
        {"fields-": [{"name": "title"}], "fields": [{"name": "title", "type": "number"}]},
    )

    assert response.status_code == 200
    title = by_name(response.json()["fields"])["title"]
    assert title["type"] == "number"
    assert title["id"] != by_name(created["fields"])["title"]["id"]


@pytest.mark.parametrize(
    "body, detail",
    [
        ({"fields": [{"name": "title", "type": "number"}]}, "field types can't be changed"),
        ({"fields-": [{"name": "title", "type": "number"}]}, "field title is a string, not a number"),
        ({"fields-": [{"name": "nope"}]}, "field nope not found"),
        ({"fields-": [{"id": "CnJiW7RWjLc9sMDtP5efqJ"}]}, "field CnJiW7RWjLc9sMDtP5efqJ not found"),
        ({"fields": [{"id": "TITLE_ID", "name": "status", "type": "string"}]}, "duplicate field name"),
        ({"fields": [{"id": "TITLE_ID", "name": "x", "type": "string"}], "fields-": [{"name": "title"}]}, None),
        ({"fields": [{"id": "TITLE_ID", "name": "x", "type": "string"}, {"name": "title", "type": "string"}]}, None),
    ],
    ids=[
        "type-change",
        "remove-wrong-type",
        "remove-unknown-name",
        "remove-unknown-id",
        "rename-collision",
        "update-and-remove",
        "updated-twice",
    ],
)
def test_patch_rejects(client, admin_headers, body, detail):
    created = create(client, admin_headers).json()
    title_id = by_name(created["fields"])["title"]["id"]
    for item in body.get("fields", []):
        if item.get("id") == "TITLE_ID":
            item["id"] = title_id

    response = patch(client, admin_headers, created, body)

    assert response.status_code == 422
    if detail:
        assert response.json() == {"detail": detail}
    assert client.get(f"/_/collections/{created['id']}", headers=admin_headers).json() == created


def test_patch_remove_needs_id_or_name(client, admin_headers):
    created = create(client, admin_headers).json()

    assert patch(client, admin_headers, created, {"fields-": [{"type": "string"}]}).status_code == 422


def test_patch_duplicate_name(client, admin_headers):
    create(client, admin_headers)
    other = create(client, admin_headers, name="authors").json()

    response = client.patch(f"/_/collections/{other['id']}", json={"name": "posts"}, headers=admin_headers)

    assert response.status_code == 409


def test_delete(client, admin_headers):
    created = create(client, admin_headers).json()

    response = client.delete(f"/_/collections/{created['id']}", headers=admin_headers)

    assert response.status_code == 204
    assert client.get(f"/_/collections/{created['id']}", headers=admin_headers).status_code == 404
    assert client.get("/_/collections", headers=admin_headers).json() == []


@pytest.mark.parametrize("method", ["get", "put", "patch", "delete"])
def test_unknown_collection(client, admin_headers, method):
    kwargs = {"json": {"name": "posts", "type": "records"}} if method in ("put", "patch") else {}

    response = client.request(method, "/_/collections/CnJiW7RWjLc9sMDtP5efqJ", headers=admin_headers, **kwargs)

    assert response.status_code == 404
    assert response.json() == {"detail": "collection not found"}


@pytest.mark.parametrize(
    "method, path",
    [
        ("post", "/_/collections"),
        ("get", "/_/collections"),
        ("get", "/_/collections/CnJiW7RWjLc9sMDtP5efqJ"),
        ("put", "/_/collections/CnJiW7RWjLc9sMDtP5efqJ"),
        ("patch", "/_/collections/CnJiW7RWjLc9sMDtP5efqJ"),
        ("delete", "/_/collections/CnJiW7RWjLc9sMDtP5efqJ"),
    ],
)
def test_requires_admin(client, method, path):
    password = "correct horse battery"
    client.post("/users", json={"name": "Ada", "email": "ada@example.com", "password": password})
    user_token = client.post("/auth", json={"email": "ada@example.com", "password": password}).json()["access_token"]

    assert client.request(method, path, json=PAYLOAD).status_code == 401
    assert (
        client.request(method, path, json=PAYLOAD, headers={"Authorization": f"Bearer {user_token}"}).status_code == 401
    )
