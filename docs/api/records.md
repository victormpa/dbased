# Records

Endpoints for a `records` collection. `{collection}` is the collection's id or its name, ignoring case. These endpoints need no token. What a record stores, and which values each field type accepts, is described in [Records](../collections/records.md).

## `GET /records/{collection}`

Lists every record in the collection, oldest first.

=== "curl"

    ```sh
    curl localhost:8000/records/posts
    ```

=== "wget"

    ```sh
    wget -qO- localhost:8000/records/posts
    ```

=== "python"

    ```python
    import httpx

    httpx.get("http://localhost:8000/records/posts")
    ```

<!-- -->

=== "200"

    ```json
    [
      {
        "id": "Wq3nFz8hKpR2sLmXvT5dYb",
        "created_at": "2026-12-04T12:00:00.000000+00:00",
        "updated_at": "2026-12-04T12:00:00.000000+00:00",
        "title": "Hello",
        "status": "draft",
        "published_on": "2026-12-04"
      }
    ]
    ```

    Oldest first.

=== "404"

    ```json
    {"detail": "collection not found"}
    ```

    Unknown collection, or a collection that isn't a records collection.

## `OPTIONS /records/{collection}`

Returns the collection's schema, the same body as [`GET /_/collections/{collection_id}`](collections.md#get-_collectionscollection_id).

=== "curl"

    ```sh
    curl -X OPTIONS localhost:8000/records/posts
    ```

=== "wget"

    ```sh
    wget -qO- --method=OPTIONS localhost:8000/records/posts
    ```

=== "python"

    ```python
    import httpx

    httpx.options("http://localhost:8000/records/posts")
    ```

<!-- -->

=== "200"

    The collection, the same body as [`GET /_/collections/{collection_id}`](collections.md#get-_collectionscollection_id).

=== "404"

    ```json
    {"detail": "collection not found"}
    ```

    Unknown collection, or a collection that isn't a records collection.

## `POST /records/{collection}`

Creates a record. Fields left out of the body are `null`.

```json
{ "title": "Hello", "status": "draft", "published_on": "2026-12-04" }
```

=== "curl"

    ```sh
    curl -X POST localhost:8000/records/posts \
      -H 'content-type: application/json' \
      -d '{"title": "Hello", "status": "draft", "published_on": "2026-12-04"}'
    ```

=== "wget"

    ```sh
    wget -qO- --method=POST localhost:8000/records/posts \
      --header='content-type: application/json' \
      --body-data='{"title": "Hello", "status": "draft", "published_on": "2026-12-04"}'
    ```

=== "python"

    ```python
    import httpx

    httpx.post(
        "http://localhost:8000/records/posts",
        json={"title": "Hello", "status": "draft", "published_on": "2026-12-04"},
    )
    ```

<!-- -->

=== "201"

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

=== "404"

    ```json
    {"detail": "collection not found"}
    ```

    Unknown collection, or a collection that isn't a records collection.

=== "422"

    Invalid values, unknown keys, and system columns (`id`, `created_at`, `updated_at`). FastAPI's usual format, with each error's `loc` set to `["body", "<field>"]`.

## `GET /records/{collection}/{id}`

Returns one record.

=== "curl"

    ```sh
    curl localhost:8000/records/posts/Wq3nFz8hKpR2sLmXvT5dYb
    ```

=== "wget"

    ```sh
    wget -qO- localhost:8000/records/posts/Wq3nFz8hKpR2sLmXvT5dYb
    ```

=== "python"

    ```python
    import httpx

    httpx.get("http://localhost:8000/records/posts/Wq3nFz8hKpR2sLmXvT5dYb")
    ```

<!-- -->

=== "200"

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

=== "404"

    ```json
    {"detail": "record not found"}
    ```

    No record with that id.

    ```json
    {"detail": "collection not found"}
    ```

    Unknown collection, or a collection that isn't a records collection.

## `PUT /records/{collection}/{id}`

Replaces every field value of the record: fields left out of the body become `null`. Updates `updated_at` and returns the record.

```json
{ "title": "Bye" }
```

=== "curl"

    ```sh
    curl -X PUT localhost:8000/records/posts/Wq3nFz8hKpR2sLmXvT5dYb \
      -H 'content-type: application/json' \
      -d '{"title": "Bye"}'
    ```

=== "wget"

    ```sh
    wget -qO- --method=PUT localhost:8000/records/posts/Wq3nFz8hKpR2sLmXvT5dYb \
      --header='content-type: application/json' \
      --body-data='{"title": "Bye"}'
    ```

=== "python"

    ```python
    import httpx

    httpx.put(
        "http://localhost:8000/records/posts/Wq3nFz8hKpR2sLmXvT5dYb",
        json={"title": "Bye"},
    )
    ```

<!-- -->

=== "200"

    ```json
    {
      "id": "Wq3nFz8hKpR2sLmXvT5dYb",
      "created_at": "2026-12-04T12:00:00.000000+00:00",
      "updated_at": "2026-12-04T12:05:00.000000+00:00",
      "title": "Bye",
      "status": null,
      "published_on": null
    }
    ```

    Fields left out of the body are `null`.

=== "404"

    ```json
    {"detail": "record not found"}
    ```

    No record with that id.

    ```json
    {"detail": "collection not found"}
    ```

    Unknown collection, or a collection that isn't a records collection.

=== "422"

    Invalid values, unknown keys, and system columns (`id`, `created_at`, `updated_at`). FastAPI's usual format, with each error's `loc` set to `["body", "<field>"]`.

## `PATCH /records/{collection}/{id}`

Not implemented yet.

=== "curl"

    ```sh
    curl -X PATCH localhost:8000/records/posts/Wq3nFz8hKpR2sLmXvT5dYb
    ```

=== "wget"

    ```sh
    wget -qO- --method=PATCH localhost:8000/records/posts/Wq3nFz8hKpR2sLmXvT5dYb
    ```

=== "python"

    ```python
    import httpx

    httpx.patch("http://localhost:8000/records/posts/Wq3nFz8hKpR2sLmXvT5dYb")
    ```

<!-- -->

=== "501"

    ```json
    {"detail": "not implemented"}
    ```

## `DELETE /records/{collection}/{id}`

Deletes the record.

=== "curl"

    ```sh
    curl -X DELETE localhost:8000/records/posts/Wq3nFz8hKpR2sLmXvT5dYb
    ```

=== "wget"

    ```sh
    wget -qO- --method=DELETE localhost:8000/records/posts/Wq3nFz8hKpR2sLmXvT5dYb
    ```

=== "python"

    ```python
    import httpx

    httpx.delete("http://localhost:8000/records/posts/Wq3nFz8hKpR2sLmXvT5dYb")
    ```

<!-- -->

=== "204"

    No response body.

=== "404"

    ```json
    {"detail": "record not found"}
    ```

    No record with that id.

    ```json
    {"detail": "collection not found"}
    ```

    Unknown collection, or a collection that isn't a records collection.
