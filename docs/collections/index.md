# Collections

Collections define user schemas: a named set of typed fields. Create and change them with the [collections API](../api/collections.md).

A collection has a `name`, a `type` (`records` or `documents`), a `description`, `rules` and a list of `fields`. Each field has a `name`, a `type` (`string`, `number`, `boolean`, `date` or `enum`), a `description` and `options`. `options` lists the allowed values of an `enum` field. It is required and must be non-empty with unique values when `type` is `enum`, and must be omitted or `null` for every other type.

`rules` is a string (default `""`) that will hold the collection's access rules for the [data endpoints](records.md). It's stored but not interpreted yet, so every request is allowed.

Collection and field names must be identifiers (`^[A-Za-z_][A-Za-z0-9_]*$`, at most 64 characters) and can't start with `sqlite_`, because they become table and column names. Like SQLite identifiers, names are compared ignoring case: collection names are unique, and field names are unique within a collection. `id`, `created_at` and `updated_at` are reserved and can't be used as field names.

A collection's `type` can't be changed after creation. Neither can a field's type, except by removing the field and creating it again (see [`PATCH`](../api/collections.md#patch-_collectionscollection_id)).

## Records tables

Every `records` collection has a table of the same name in `data.sqlite`, next to `system.sqlite` in the data directory. `documents` collections have no table. The table starts with three system columns, followed by one nullable column per field:

| Column / field type | SQLite column            |
| ------------------- | ------------------------ |
| `id`                | `VARCHAR(22)` primary key |
| `created_at`        | `TEXT NOT NULL`          |
| `updated_at`        | `TEXT NOT NULL`          |
| `string`            | `TEXT`                   |
| `number`            | `NUMERIC`                |
| `boolean`           | `INTEGER`                |
| `date`              | `TEXT`                   |
| `enum`              | `TEXT` (no `CHECK`; values are validated by dbased) |

The collection endpoints keep the table in step:

- `POST` creates it.
- `DELETE` drops it, **with all its records**.
- `PUT` and `PATCH` rename the table when `name` changes, rename columns for renamed fields, add columns for new fields, and drop the columns of removed fields, **with their data**.

Each request changes `system.sqlite` and `data.sqlite` together. If either change fails, neither database is changed. At startup, dbased creates the table of any `records` collection that doesn't have one yet.

## Database tables

These tables in `system.sqlite` hold the collection definitions:

| Table               | Columns                                                                                                                                         |
| ------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| `collections`       | `id`, `name` (unique), `type` (`records`/`documents`), `description`, `rules`, `created_at`, `updated_at`                                                |
| `collection_fields` | `id`, `collection_id` → `collections.id`, `name` (unique per collection), `type`, `description`, `options` (JSON, enum values), `created_at`, `updated_at` |

All ids are short UUIDs and all timestamps are UTC, as everywhere else in dbased.
