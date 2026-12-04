# Admin console

The admin console is the part of dbased used to manage the server. It lives under the `/_` path prefix and has its own accounts. Admins are stored separately from regular users, and the two kinds of account can't use each other's tokens.

## Enabling and disabling

The console is controlled by `CONSOLE_ENABLED` in `dbased/config.py` (default `True`):

```python
class Config:
    CONSOLE_ENABLED: bool = True
```

You can also set it for a single run with the `serve` command:

```sh
poetry run dbased serve --no-console   # CONSOLE_ENABLED = False
poetry run dbased serve --console      # CONSOLE_ENABLED = True
```

Without either flag, the value in `Config` is used.

When it is `False`, the console router is not mounted and every `/_` path returns `404`. The flag is read once, when the server module is imported, so changing it on a running server has no effect. Restart the server after changing it.

## Creating an admin

There is no sign-up endpoint for admins. Create them from the command line:

```sh
poetry run dbased admin create --name "Root" --email root@example.com
```

| Option             | Description                                                     |
| ------------------ | --------------------------------------------------------------- |
| `--name`           | Display name (1–255 characters). Required.                      |
| `--email`          | Login email. Required. Stored lowercased and must be unique.    |
| `--password`       | Password (8–1024 characters). Prompted for twice when omitted. |
| `--data-directory` | Directory holding `system.sqlite`. Defaults to `$cwd/data`.     |

The command applies any pending database migrations before inserting the admin, so it works on a fresh data directory. On success it prints the new admin's id:

```
Created admin CnJiW7RWjLc9sMDtP5efqJ (root@example.com)
```

It exits with an error if the email is already registered (exit code `1`) or the input is invalid (exit code `2`).

Point `--data-directory` at the same directory you pass to `dbased serve`, or the admin will be created in a different database.

## Endpoints

### `POST /_/auth`

Logs in an admin and returns a bearer token.

Request:

```json
{ "email": "root@example.com", "password": "correct horse battery" }
```

The email is case-insensitive.

Response `200`:

```json
{
  "access_token": "rxFO4P6DSaVtz7ggn2pCYZZMYAmQD2IPpx3L2PDXpxU",
  "token_type": "bearer",
  "expires_at": "2027-01-03T02:00:46.426490Z"
}
```

Errors:

- `401` `{"detail": "invalid email or password"}` — unknown email or wrong password. Regular user credentials are rejected here too.
- `422` — malformed body (e.g. an invalid email).

Example:

```sh
curl -X POST localhost:8000/_/auth \
  -H 'content-type: application/json' \
  -d '{"email": "root@example.com", "password": "correct horse battery"}'
```

### `GET /_/`

The console's home page. It currently returns a placeholder HTML page; the console UI will be served from here later.

## Tokens

Admin tokens work like user tokens but are kept apart from them:

- They are valid for 30 days (`SESSION_TTL` in `dbased/config.py`).
- Only a SHA-256 hash of the token is stored, in the `admin_sessions` table. A session can be revoked by setting its `active` column to false.
- An admin token is rejected by user endpoints such as `/me`, and a user token is rejected by admin endpoints.

Send the token in the `Authorization` header:

```
Authorization: Bearer <access_token>
```

## Protecting new console routes

Add routes to the router in `dbased/routes/admin.py` and require an admin with the `get_current_admin` dependency from `dbased/auth.py`:

```python
from typing import Annotated

from fastapi import Depends

from dbased.auth import get_current_admin
from dbased.models import Admin


@router.get("/something")
def something(admin: Annotated[Admin, Depends(get_current_admin)]):
    ...
```

Requests without a valid token get `401` with `WWW-Authenticate: Bearer`. This includes missing tokens, unknown, expired or inactive sessions, and user tokens.

## Database tables

| Table            | Columns                                                                                                   |
| ---------------- | --------------------------------------------------------------------------------------------------------- |
| `admins`         | `id`, `name`, `email` (unique), `password` (argon2 hash), `created_at`, `updated_at`                      |
| `admin_sessions` | `id`, `admin_id` → `admins.id`, `hash` (SHA-256 of the token, unique), `expires_at`, `active`             |

All ids are short UUIDs and all timestamps are UTC, as everywhere else in dbased.
