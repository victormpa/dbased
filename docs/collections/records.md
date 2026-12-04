# Records

Each [collection](index.md) gets data endpoints under its type: `/records/{collection}` for `records` collections, and `/documents/{collection}` for `documents` collections. `{collection}` is the collection's id or its name, ignoring case. A collection that doesn't exist, or that has the other type, returns `404` `{"detail": "collection not found"}`.

The collection is looked up on every request, so changes made through `/_/collections` apply right away. A renamed collection answers only to its new name, and new or renamed fields can be used immediately.

These endpoints need no token. Each request is checked against the collection's `rules`, but rules aren't interpreted yet, so every request is allowed.

## Records

A record has the system values `id` (a short UUID), `created_at` and `updated_at`, plus one value per field. Any field value can be `null`. Each type accepts these JSON values:

| Field type | Accepted value                                                                                                |
| ---------- | ------------------------------------------------------------------------------------------------------------- |
| `string`   | a string                                                                                                      |
| `number`   | a number (not a boolean or a numeric string)                                                                  |
| `boolean`  | `true` or `false`                                                                                             |
| `date`     | an ISO 8601 date (`2026-12-04`) or a datetime with a timezone; datetimes are stored and returned in UTC |
| `enum`     | one of the field's `options`                                                                                  |

Invalid values, unknown keys and system columns (`id`, `created_at`, `updated_at`) in a request body return `422` in FastAPI's usual format, with each error's `loc` set to `["body", "<field>"]`.

### `GET /records/{collection}`

Lists every record in the collection, oldest first.

### `OPTIONS /records/{collection}`

Returns the collection's schema, the same body as [`GET /_/collections/{collection_id}`](../api/collections.md#get-_collectionscollection_id).

### `POST /records/{collection}`

Creates a record. Fields left out of the body are `null`.

```json
{ "title": "Hello", "status": "draft", "published_on": "2026-12-04" }
```

Response `201`:

```json
{
  "id": "Wq3nFz8hKpR2sLmXvT5dYb",
  "created_at": "2026-12-04T12:00:00.000000+00:00",
  "updated_at": "2026-12-04T12:00:00.000000+00:00",
  "title": "Hello",
  "status": "draft",
  "published_on": "2026-12-04"
}
```

### `GET /records/{collection}/{id}`

Returns one record, or `404` `{"detail": "record not found"}`.

### `PUT /records/{collection}/{id}`

Replaces every field value of the record: fields left out of the body become `null`. Updates `updated_at` and returns the record, or `404`.

### `PATCH /records/{collection}/{id}`

Not implemented yet; returns `501`.

### `DELETE /records/{collection}/{id}`

Deletes the record. Returns `204`, or `404` if it doesn't exist.

## Documents

`OPTIONS /documents/{collection}` returns the schema of a `documents` collection. The other routes (`GET`, `POST` on `/documents/{collection}`, and `GET`, `PUT`, `PATCH`, `DELETE` on `/documents/{collection}/{id}`) exist but return `501` until documents get their storage.
