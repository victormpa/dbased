# Collections

Every collection endpoint requires an admin token; see [Authentication](auth.md). What a collection is — its name, type, fields, rules, and the tables behind it — is described in [Collections](../collections/index.md).

## `POST /_/collections`

Creates a collection along with its fields.

```json
{
  "name": "posts",
  "type": "records",
  "description": "Blog posts",
  "rules": "",
  "fields": [
    { "name": "title", "type": "string" },
    { "name": "status", "type": "enum", "options": ["draft", "published"] }
  ]
}
```

=== "curl"

    ```sh
    curl -X POST localhost:8000/_/collections \
      -H 'content-type: application/json' \
      -H 'authorization: Bearer <access_token>' \
      -d '{"name": "posts", "type": "records", "description": "Blog posts", "rules": "", "fields": [{"name": "title", "type": "string"}, {"name": "status", "type": "enum", "options": ["draft", "published"]}]}'
    ```

=== "wget"

    ```sh
    wget -qO- --method=POST localhost:8000/_/collections \
      --header='content-type: application/json' \
      --header='authorization: Bearer <access_token>' \
      --body-data='{"name": "posts", "type": "records", "description": "Blog posts", "rules": "", "fields": [{"name": "title", "type": "string"}, {"name": "status", "type": "enum", "options": ["draft", "published"]}]}'
    ```

=== "python"

    ```python
    import httpx

    httpx.post(
        "http://localhost:8000/_/collections",
        headers={"authorization": "Bearer <access_token>"},
        json={
            "name": "posts",
            "type": "records",
            "description": "Blog posts",
            "rules": "",
            "fields": [
                {"name": "title", "type": "string"},
                {"name": "status", "type": "enum", "options": ["draft", "published"]},
            ],
        },
    )
    ```

<!-- -->

=== "201"

    ```json
    {
      "id": "kTBAfQ2mLc9sMDtP5efqJa",
      "name": "posts",
      "type": "records",
      "description": "Blog posts",
      "rules": "",
      "fields": [
        {
          "id": "a8NAszmgo6HbFZCfDe994a",
          "name": "status",
          "type": "enum",
          "description": "",
          "options": ["draft", "published"],
          "created_at": "2026-12-03T23:50:00.000000Z",
          "updated_at": "2026-12-03T23:50:00.000000Z"
        },
        {
          "id": "5UtwfbwDBw6jhzBohyotEE",
          "name": "title",
          "type": "string",
          "description": "",
          "options": null,
          "created_at": "2026-12-03T23:50:00.000000Z",
          "updated_at": "2026-12-03T23:50:00.000000Z"
        }
      ],
      "created_at": "2026-12-03T23:50:00.000000Z",
      "updated_at": "2026-12-03T23:50:00.000000Z"
    }
    ```

    Fields are always returned sorted by name.

=== "409"

    ```json
    {"detail": "collection name already exists"}
    ```

    This includes names that differ only in case.

=== "422"

    Invalid or reserved name, invalid type, invalid `options`, or duplicate field names.

## `GET /_/collections`

Lists every collection with its fields.

=== "curl"

    ```sh
    curl localhost:8000/_/collections \
      -H 'authorization: Bearer <access_token>'
    ```

=== "wget"

    ```sh
    wget -qO- localhost:8000/_/collections \
      --header='authorization: Bearer <access_token>'
    ```

=== "python"

    ```python
    import httpx

    httpx.get(
        "http://localhost:8000/_/collections",
        headers={"authorization": "Bearer <access_token>"},
    )
    ```

<!-- -->

=== "200"

    ```json
    [
      {
        "id": "kTBAfQ2mLc9sMDtP5efqJa",
        "name": "posts",
        "type": "records",
        "description": "Blog posts",
        "rules": "",
        "fields": [
          {
            "id": "a8NAszmgo6HbFZCfDe994a",
            "name": "status",
            "type": "enum",
            "description": "",
            "options": ["draft", "published"],
            "created_at": "2026-12-03T23:50:00.000000Z",
            "updated_at": "2026-12-03T23:50:00.000000Z"
          },
          {
            "id": "5UtwfbwDBw6jhzBohyotEE",
            "name": "title",
            "type": "string",
            "description": "",
            "options": null,
            "created_at": "2026-12-03T23:50:00.000000Z",
            "updated_at": "2026-12-03T23:50:00.000000Z"
          }
        ],
        "created_at": "2026-12-03T23:50:00.000000Z",
        "updated_at": "2026-12-03T23:50:00.000000Z"
      }
    ]
    ```

    Collections are sorted by name. Fields are always returned sorted by name.

## `GET /_/collections/{collection_id}`

Returns one collection.

=== "curl"

    ```sh
    curl localhost:8000/_/collections/kTBAfQ2mLc9sMDtP5efqJa \
      -H 'authorization: Bearer <access_token>'
    ```

=== "wget"

    ```sh
    wget -qO- localhost:8000/_/collections/kTBAfQ2mLc9sMDtP5efqJa \
      --header='authorization: Bearer <access_token>'
    ```

=== "python"

    ```python
    import httpx

    httpx.get(
        "http://localhost:8000/_/collections/kTBAfQ2mLc9sMDtP5efqJa",
        headers={"authorization": "Bearer <access_token>"},
    )
    ```

<!-- -->

=== "200"

    ```json
    {
      "id": "kTBAfQ2mLc9sMDtP5efqJa",
      "name": "posts",
      "type": "records",
      "description": "Blog posts",
      "rules": "",
      "fields": [
        {
          "id": "a8NAszmgo6HbFZCfDe994a",
          "name": "status",
          "type": "enum",
          "description": "",
          "options": ["draft", "published"],
          "created_at": "2026-12-03T23:50:00.000000Z",
          "updated_at": "2026-12-03T23:50:00.000000Z"
        },
        {
          "id": "5UtwfbwDBw6jhzBohyotEE",
          "name": "title",
          "type": "string",
          "description": "",
          "options": null,
          "created_at": "2026-12-03T23:50:00.000000Z",
          "updated_at": "2026-12-03T23:50:00.000000Z"
        }
      ],
      "created_at": "2026-12-03T23:50:00.000000Z",
      "updated_at": "2026-12-03T23:50:00.000000Z"
    }
    ```

    Fields are always returned sorted by name.

=== "404"

    ```json
    {"detail": "collection not found"}
    ```

## `PUT /_/collections/{collection_id}`

Replaces the whole collection. `name` and `type` are required, an omitted `description` or `rules` becomes `""`, and `fields` is the complete new list:

- An item with an `id` updates that existing field, and can rename it.
- An item without an `id` creates a new field.
- Existing fields left out of the list are deleted.

```json
{
  "name": "posts",
  "type": "records",
  "description": "Posts on the blog",
  "fields": [
    { "id": "5UtwfbwDBw6jhzBohyotEE", "name": "headline", "type": "string" },
    { "name": "published", "type": "boolean" }
  ]
}
```

=== "curl"

    ```sh
    curl -X PUT localhost:8000/_/collections/kTBAfQ2mLc9sMDtP5efqJa \
      -H 'content-type: application/json' \
      -H 'authorization: Bearer <access_token>' \
      -d '{"name": "posts", "type": "records", "description": "Posts on the blog", "fields": [{"id": "5UtwfbwDBw6jhzBohyotEE", "name": "headline", "type": "string"}, {"name": "published", "type": "boolean"}]}'
    ```

=== "wget"

    ```sh
    wget -qO- --method=PUT localhost:8000/_/collections/kTBAfQ2mLc9sMDtP5efqJa \
      --header='content-type: application/json' \
      --header='authorization: Bearer <access_token>' \
      --body-data='{"name": "posts", "type": "records", "description": "Posts on the blog", "fields": [{"id": "5UtwfbwDBw6jhzBohyotEE", "name": "headline", "type": "string"}, {"name": "published", "type": "boolean"}]}'
    ```

=== "python"

    ```python
    import httpx

    httpx.put(
        "http://localhost:8000/_/collections/kTBAfQ2mLc9sMDtP5efqJa",
        headers={"authorization": "Bearer <access_token>"},
        json={
            "name": "posts",
            "type": "records",
            "description": "Posts on the blog",
            "fields": [
                {"id": "5UtwfbwDBw6jhzBohyotEE", "name": "headline", "type": "string"},
                {"name": "published", "type": "boolean"},
            ],
        },
    )
    ```

<!-- -->

=== "200"

    ```json
    {
      "id": "kTBAfQ2mLc9sMDtP5efqJa",
      "name": "posts",
      "type": "records",
      "description": "Posts on the blog",
      "rules": "",
      "fields": [
        {
          "id": "5UtwfbwDBw6jhzBohyotEE",
          "name": "headline",
          "type": "string",
          "description": "",
          "options": null,
          "created_at": "2026-12-03T23:50:00.000000Z",
          "updated_at": "2026-12-04T00:10:00.000000Z"
        },
        {
          "id": "9bK2mNqR4sT7vW8xYzAaBb",
          "name": "published",
          "type": "boolean",
          "description": "",
          "options": null,
          "created_at": "2026-12-04T00:10:00.000000Z",
          "updated_at": "2026-12-04T00:10:00.000000Z"
        }
      ],
      "created_at": "2026-12-03T23:50:00.000000Z",
      "updated_at": "2026-12-04T00:10:00.000000Z"
    }
    ```

    Fields are always returned sorted by name.

=== "404"

    ```json
    {"detail": "collection not found"}
    ```

=== "409"

    ```json
    {"detail": "collection name already exists"}
    ```

    This includes names that differ only in case.

=== "422"

    Invalid or reserved name, invalid type, invalid `options`, or duplicate field names.

    ```json
    {"detail": "field CnJiW7RWjLc9sMDtP5efqJ doesn't belong to this collection"}
    ```

    ```json
    {"detail": "collection type can't be changed"}
    ```

    ```json
    {"detail": "field types can't be changed"}
    ```

## `PATCH /_/collections/{collection_id}`

Changes only what you send. `name`, `description` and `rules` are updated when present and can't be `null`, and `type` can't change. Fields are changed with two lists. Fields mentioned in neither list stay as they are.

```json
{
  "fields": [
    { "name": "foo", "type": "date" }
  ],
  "fields-": [
    { "name": "bar" }
  ]
}
```

`fields` creates or updates fields:

- An item with an `id` updates that field, and can rename it.
- An item without an `id` updates the field with the same name, ignoring case, or creates it if there is none.
- An update keeps the field's `type`. Attributes left out of the item, such as `description`, keep their current values.

`fields-` removes fields. Each item names one field by `name` (ignoring case) or `id`. If it also has a `type`, the type must match the field's, which guards against removing the wrong field.

Removing a field and adding one with the same name in a single request drops the field and creates a new one. This is how you change a field's type. The new field gets a new `id`, and the old column's data is lost:

```json
{
  "fields-": [{ "name": "views" }],
  "fields": [{ "name": "views", "type": "string" }]
}
```

=== "curl"

    ```sh
    curl -X PATCH localhost:8000/_/collections/kTBAfQ2mLc9sMDtP5efqJa \
      -H 'content-type: application/json' \
      -H 'authorization: Bearer <access_token>' \
      -d '{"fields": [{"name": "foo", "type": "date"}], "fields-": [{"name": "bar"}]}'
    ```

=== "wget"

    ```sh
    wget -qO- --method=PATCH localhost:8000/_/collections/kTBAfQ2mLc9sMDtP5efqJa \
      --header='content-type: application/json' \
      --header='authorization: Bearer <access_token>' \
      --body-data='{"fields": [{"name": "foo", "type": "date"}], "fields-": [{"name": "bar"}]}'
    ```

=== "python"

    ```python
    import httpx

    httpx.patch(
        "http://localhost:8000/_/collections/kTBAfQ2mLc9sMDtP5efqJa",
        headers={"authorization": "Bearer <access_token>"},
        json={
            "fields": [{"name": "foo", "type": "date"}],
            "fields-": [{"name": "bar"}],
        },
    )
    ```

<!-- -->

=== "200"

    ```json
    {
      "id": "kTBAfQ2mLc9sMDtP5efqJa",
      "name": "posts",
      "type": "records",
      "description": "Blog posts",
      "rules": "",
      "fields": [
        {
          "id": "a8NAszmgo6HbFZCfDe994a",
          "name": "status",
          "type": "enum",
          "description": "",
          "options": ["draft", "published"],
          "created_at": "2026-12-03T23:50:00.000000Z",
          "updated_at": "2026-12-03T23:50:00.000000Z"
        },
        {
          "id": "5UtwfbwDBw6jhzBohyotEE",
          "name": "title",
          "type": "string",
          "description": "",
          "options": null,
          "created_at": "2026-12-03T23:50:00.000000Z",
          "updated_at": "2026-12-03T23:50:00.000000Z"
        }
      ],
      "created_at": "2026-12-03T23:50:00.000000Z",
      "updated_at": "2026-12-04T00:20:00.000000Z"
    }
    ```

    The body is the updated collection. Changing fields bumps `updated_at`. Fields are always returned sorted by name.

=== "404"

    ```json
    {"detail": "collection not found"}
    ```

=== "409"

    ```json
    {"detail": "collection name already exists"}
    ```

    This includes names that differ only in case.

=== "422"

    Invalid or reserved name, invalid type, invalid `options`, or duplicate field names.

    ```json
    {"detail": "field CnJiW7RWjLc9sMDtP5efqJ doesn't belong to this collection"}
    ```

    ```json
    {"detail": "collection type can't be changed"}
    ```

    ```json
    {"detail": "field types can't be changed"}
    ```

    ```json
    {"detail": "`name` can't be null"}
    ```

    `description` and `rules` are rejected the same way.

    ```json
    {"detail": "field bar not found"}
    ```

    A `fields-` item matched no field. The detail uses the `name` or `id` that was sent.

    ```json
    {"detail": "field title is a string, not a number"}
    ```

    A `fields-` item's `type` doesn't match the field.

    ```json
    {"detail": "field 5UtwfbwDBw6jhzBohyotEE can't be both updated and removed"}
    ```

    ```json
    {"detail": "a field can only be updated once per request"}
    ```

    The same field was both updated (by `id`) and removed, or updated twice.

    ```json
    {"detail": "duplicate field name"}
    ```

    The changes would leave two fields with the same name, for example renaming onto an existing field.

## `DELETE /_/collections/{collection_id}`

Deletes the collection and its fields, and drops its records table.

=== "curl"

    ```sh
    curl -X DELETE localhost:8000/_/collections/kTBAfQ2mLc9sMDtP5efqJa \
      -H 'authorization: Bearer <access_token>'
    ```

=== "wget"

    ```sh
    wget -qO- --method=DELETE localhost:8000/_/collections/kTBAfQ2mLc9sMDtP5efqJa \
      --header='authorization: Bearer <access_token>'
    ```

=== "python"

    ```python
    import httpx

    httpx.delete(
        "http://localhost:8000/_/collections/kTBAfQ2mLc9sMDtP5efqJa",
        headers={"authorization": "Bearer <access_token>"},
    )
    ```

<!-- -->

=== "204"

    No response body.

=== "404"

    ```json
    {"detail": "collection not found"}
    ```
