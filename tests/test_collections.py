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
    assert created.keys() == {"id", "name", "type", "description", "fields", "created_at", "updated_at"}
    assert created["name"] == "posts"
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
        {"fields": [{"name": "title", "type": "string"}, {"name": "title", "type": "number"}]},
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
        f"/_/collections/{created['id']}", json={"description": "Updated", "type": "documents"}, headers=admin_headers
    )

    assert response.status_code == 200
    updated = response.json()
    assert updated["description"] == "Updated"
    assert updated["type"] == "documents"
    assert updated["name"] == "posts"
    assert updated["fields"] == created["fields"]
    assert updated["updated_at"] > created["updated_at"]


def test_patch_null_is_rejected(client, admin_headers):
    created = create(client, admin_headers).json()

    response = client.patch(f"/_/collections/{created['id']}", json={"name": None}, headers=admin_headers)

    assert response.status_code == 422


def test_patch_replaces_fields(client, admin_headers):
    created = create(client, admin_headers).json()
    title = by_name(created["fields"])["title"]

    response = client.patch(
        f"/_/collections/{created['id']}",
        json={
            "fields": [
                {"id": title["id"], "name": "headline", "type": "string", "description": "Renamed"},
                # Reuses the name of the field being removed.
                {"name": "status", "type": "boolean"},
            ]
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


def test_patch_rejects_foreign_field_id(client, admin_headers):
    posts = create(client, admin_headers).json()
    other = create(client, admin_headers, name="authors").json()
    foreign = other["fields"][0]

    response = client.patch(
        f"/_/collections/{posts['id']}",
        json={"fields": [{"id": foreign["id"], "name": "title", "type": "string"}]},
        headers=admin_headers,
    )

    assert response.status_code == 422
    assert client.get(f"/_/collections/{posts['id']}", headers=admin_headers).json() == posts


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


@pytest.mark.parametrize("method", ["get", "patch", "delete"])
def test_unknown_collection(client, admin_headers, method):
    kwargs = {"json": {}} if method == "patch" else {}

    response = client.request(method, "/_/collections/CnJiW7RWjLc9sMDtP5efqJ", headers=admin_headers, **kwargs)

    assert response.status_code == 404
    assert response.json() == {"detail": "collection not found"}


@pytest.mark.parametrize(
    "method, path",
    [
        ("post", "/_/collections"),
        ("get", "/_/collections"),
        ("get", "/_/collections/CnJiW7RWjLc9sMDtP5efqJ"),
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
