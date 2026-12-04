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

Response `201`:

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

Errors:

- `409` `{"detail": "collection name already exists"}` — this includes names that differ only in case.
- `422` — invalid or reserved name, invalid type, invalid `options`, or duplicate field names.

## `GET /_/collections`

Lists every collection with its fields, sorted by name.

## `GET /_/collections/{collection_id}`

Returns one collection, or `404` `{"detail": "collection not found"}`.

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

Returns the updated collection. Errors are the same as for `POST`, plus:

- `404` for an unknown collection.
- `422` when a field `id` doesn't belong to this collection.
- `422` `{"detail": "collection type can't be changed"}`.
- `422` `{"detail": "field types can't be changed"}`.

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
- An update keeps the field's `type`; sending a different one returns `422`. Attributes left out of the item, such as `description`, keep their current values.

`fields-` removes fields. Each item names one field by `name` (ignoring case) or `id`. If it also has a `type`, the type must match the field's, which guards against removing the wrong field.

Removing a field and adding one with the same name in a single request drops the field and creates a new one. This is how you change a field's type. The new field gets a new `id`, and the old column's data is lost:

```json
{
  "fields-": [{ "name": "views" }],
  "fields": [{ "name": "views", "type": "string" }]
}
```

Changing fields bumps the collection's `updated_at`. Errors, in addition to those of `PUT`:

- `422` `{"detail": "field <name or id> not found"}` — a `fields-` item matches no field.
- `422` `{"detail": "field <name> is a <type>, not a <type>"}` — a `fields-` item's `type` doesn't match.
- `422` when the same field is both updated (by `id`) and removed, or updated twice.
- `422` `{"detail": "duplicate field name"}` — the changes would leave two fields with the same name, e.g. renaming onto an existing field.

## `DELETE /_/collections/{collection_id}`

Deletes the collection and its fields, and drops its records table. Returns `204`, or `404` if the collection doesn't exist.
