
## User Authentication

Users sign up and log in with an email and password. Login returns a bearer token for endpoints such as `/me`. Users are stored separately from [admins](../admin.md), and neither kind of account can use the other's tokens. Admin login is described in [Admin Authentication](#admin-authentication).

### `POST /users`

Creates a user. The email is case-insensitive and stored lowercased. Call [`POST /auth`](#post-auth) to get a token.

```json
{ "name": "Ada", "email": "ada@example.com", "password": "correct horse battery" }
```

=== "curl"

    ```sh
    curl -X POST localhost:8000/users \
      -H 'content-type: application/json' \
      -d '{"name": "Ada", "email": "ada@example.com", "password": "correct horse battery"}'
    ```

=== "wget"

    ```sh
    wget -qO- --method=POST localhost:8000/users \
      --header='content-type: application/json' \
      --body-data='{"name": "Ada", "email": "ada@example.com", "password": "correct horse battery"}'
    ```

=== "python"

    ```python
    import httpx

    httpx.post(
        "http://localhost:8000/users",
        json={"name": "Ada", "email": "ada@example.com", "password": "correct horse battery"},
    )
    ```

<!-- -->

=== "201"

    ```json
    {
      "id": "CnJiW7RWjLc9sMDtP5efqJ",
      "name": "Ada",
      "email": "ada@example.com",
      "created_at": "2026-12-04T02:00:46.426490Z",
      "updated_at": "2026-12-04T02:00:46.426490Z"
    }
    ```

    !!! note

        The password is omitted.

=== "409"

    ```json
    {"detail": "email already registered"}
    ```

    This includes emails that differ only in case.

=== "422"

    Invalid email, a name outside 1–255 characters, or a password outside 8–1024 characters.

### `POST /auth`

Logs in a user and returns a bearer token.

```json
{ "email": "ada@example.com", "password": "correct horse battery" }
```

The email is case-insensitive.

=== "curl"

    ```sh
    curl -X POST localhost:8000/auth \
      -H 'content-type: application/json' \
      -d '{"email": "ada@example.com", "password": "correct horse battery"}'
    ```

=== "wget"

    ```sh
    wget -qO- --method=POST localhost:8000/auth \
      --header='content-type: application/json' \
      --body-data='{"email": "ada@example.com", "password": "correct horse battery"}'
    ```

=== "python"

    ```python
    import httpx

    httpx.post(
        "http://localhost:8000/auth",
        json={"email": "ada@example.com", "password": "correct horse battery"},
    )
    ```

<!-- -->

=== "200"

    ```json
    {
      "access_token": "rxFO4P6DSaVtz7ggn2pCYZZMYAmQD2IPpx3L2PDXpxU",
      "token_type": "bearer",
      "expires_at": "2027-01-03T02:00:46.426490Z"
    }
    ```

=== "401"

    ```json
    {"detail": "invalid email or password"}
    ```

    Unknown email or wrong password. Admin credentials are rejected here too. The response includes `WWW-Authenticate: Bearer`.

=== "422"

    Malformed body (e.g. an invalid email, or a password longer than 1024 characters).

### `GET /me`

Returns the signed-in user. Send the token as described in [Tokens](#tokens).

=== "curl"

    ```sh
    curl localhost:8000/me \
      -H 'authorization: Bearer <access_token>'
    ```

=== "wget"

    ```sh
    wget -qO- localhost:8000/me \
      --header='authorization: Bearer <access_token>'
    ```

=== "python"

    ```python
    import httpx

    httpx.get(
        "http://localhost:8000/me",
        headers={"authorization": "Bearer <access_token>"},
    )
    ```

<!-- -->

=== "200"

    ```json
    {
      "id": "CnJiW7RWjLc9sMDtP5efqJ",
      "name": "Ada",
      "email": "ada@example.com",
      "created_at": "2026-12-04T02:00:46.426490Z",
      "updated_at": "2026-12-04T02:00:46.426490Z"
    }
    ```

=== "401"

    ```json
    {"detail": "invalid or expired token"}
    ```

    The response includes `WWW-Authenticate: Bearer`. This includes missing tokens, unknown, expired or inactive sessions, and admin tokens.

## Admin Authentication

Admin endpoints (everything under `/_`) require an admin bearer token. Get one by logging in with an admin's email and password. Admins are created from the command line; see [Creating an admin](../admin.md#creating-an-admin).

### `POST /_/auth`

Logs in an admin and returns a bearer token.

```json
{ "email": "root@example.com", "password": "correct horse battery" }
```

The email is case-insensitive.

=== "curl"

    ```sh
    curl -X POST localhost:8000/_/auth \
      -H 'content-type: application/json' \
      -d '{"email": "root@example.com", "password": "correct horse battery"}'
    ```

=== "wget"

    ```sh
    wget -qO- --method=POST localhost:8000/_/auth \
      --header='content-type: application/json' \
      --body-data='{"email": "root@example.com", "password": "correct horse battery"}'
    ```

=== "python"

    ```python
    import httpx

    httpx.post(
        "http://localhost:8000/_/auth",
        json={"email": "root@example.com", "password": "correct horse battery"},
    )
    ```

<!-- -->

=== "200"

    ```json
    {
      "access_token": "rxFO4P6DSaVtz7ggn2pCYZZMYAmQD2IPpx3L2PDXpxU",
      "token_type": "bearer",
      "expires_at": "2027-01-03T02:00:46.426490Z"
    }
    ```

=== "401"

    ```json
    {"detail": "invalid email or password"}
    ```

    Unknown email or wrong password. Regular user credentials are rejected here too.

=== "422"

    Malformed body (e.g. an invalid email).

## Tokens

Login returns a bearer token. User tokens and admin tokens follow the same rules and stay on separate sessions: a user token is rejected by admin endpoints, and an admin token is rejected by user endpoints such as `/me`.

- They are valid for 30 days (`SESSION_TTL` in `dbased/config.py`).
- Only a SHA-256 hash of the token is stored, in `user_sessions` for a user and `admin_sessions` for an admin. A session can be revoked by setting its `active` column to false.

Send the token in the `Authorization` header:

```
Authorization: Bearer <access_token>
```

Requests without a valid token get `401` `{"detail": "invalid or expired token"}` with `WWW-Authenticate: Bearer`. This includes missing tokens, unknown, expired or inactive sessions, and a token issued to the other kind of account.
