# Admin

Admins manage the server: they create and change [collections](api/collections.md) and see the scheduled tasks. Admin endpoints live under the `/_` path prefix. Admins are stored separately from regular users, and neither kind of account can use the other's tokens. See [Admin Authentication](api/auth.md#admin-authentication) for logging in.

## Enabling and disabling

The admin routes are controlled by `CONSOLE_ENABLED` in `dbased/config.py` (default `True`):

```python
class Config:
    CONSOLE_ENABLED: bool = True
```

You can also set it for a single run with the `serve` command:

```sh
dbased serve --no-console   # CONSOLE_ENABLED = False
dbased serve --console      # CONSOLE_ENABLED = True
```

Without either flag, the value in `Config` is used.

When it is `False`, the admin router is not mounted and every `/_` path returns `404`. The flag is read once, when the server module is imported, so changing it on a running server has no effect. Restart the server after changing it.

`GET /_/` currently returns a placeholder HTML page.

## Creating an admin

There is no sign-up endpoint for admins. Create them from the command line:

```sh
dbased admin create --name "Root" --email root@example.com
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

## Protecting new admin routes

Add a module to the `dbased/routes/admin/` package, include its router from `dbased/routes/admin/__init__.py`, and require an admin on each route with the `get_current_admin` dependency from `dbased/auth.py`:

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

| Table            | Columns                                                                                       |
| ---------------- | --------------------------------------------------------------------------------------------- |
| `admins`         | `id`, `name`, `email` (unique), `password` (argon2 hash), `created_at`, `updated_at`          |
| `admin_sessions` | `id`, `admin_id` → `admins.id`, `hash` (SHA-256 of the token, unique), `expires_at`, `active` |

All ids are short UUIDs and all timestamps are UTC, as everywhere else in dbased.
