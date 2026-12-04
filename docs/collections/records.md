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

The endpoints are described in [Records](../api/records.md).

## Documents

`OPTIONS /documents/{collection}` returns the schema of a `documents` collection. The other routes (`GET`, `POST` on `/documents/{collection}`, and `GET`, `PUT`, `PATCH`, `DELETE` on `/documents/{collection}/{id}`) exist but return `501` until documents get their storage.
