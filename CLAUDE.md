# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

`dbased` is a Python (>=3.13, Poetry) FastAPI server backed by SQLAlchemy 2 + SQLite with Alembic migrations, plus a Flutter web console in `console/` (still the default Flutter template).

## Commands

The Makefile calls the tools directly, so run it inside the Poetry env (`poetry run make ...` or an activated venv).

- `poetry run make lint` — isort, black, flake8 over `dbased` and `tests` (line length 120)
- `poetry run make test` — full pytest suite with coverage
- `poetry run pytest tests/test_models.py::test_create_user` — a single test
- `poetry run dbased serve [--host] [--port] [--data-directory DIR] [--console/--no-console]` — run the server (database at `DIR/system.sqlite`, default `$cwd/data`)
- `poetry run make migration m="describe change"` — autogenerate an Alembic revision

## Architecture

Startup flow, spread across `dbased/cli.py` → `dbased/server.py` → `dbased/db.py`:

1. `dbased serve` stores the resolved data directory on `app.state.data_dir` and calls `uvicorn.run(app, ...)` with the app **object** (not an import string), so `--reload` / multiple workers aren't supported.
2. The FastAPI `lifespan` creates the engine (`create_db_engine`), runs `migrate()` (Alembic `upgrade head` on that engine's connection), then binds `SessionLocal`. `/ready` returns 503 until this finishes; `/healthy` is always 200.
3. Routes get a session via `Depends(dbased.db.get_session)`.
4. It also opens `DIR/data.sqlite` (`create_data_engine`, bound to `DataSessionLocal`; routes use `Depends(get_data_session)`) and runs `records.sync()`, which creates any missing records table.

### Records tables (`data.sqlite`)

Each `records` collection has a table of the same name in `data.sqlite`, with `id`, `created_at` and `updated_at` columns plus one column per field. Its schema comes from the `collections` metadata, not Alembic. The DDL helpers are in `dbased/records.py`, and the collection routes in `dbased/routes/admin/collections.py` run them inside the same request as the system changes (`_save`). The data engine takes over `BEGIN` so DDL runs in a transaction and rolls back together with the request.

The public data routers (`dbased/routes/records.py` at `/records`, `dbased/routes/documents.py` at `/documents`, which is still stubs) declare `/{collection}` and `/{collection}/{id}` once. Every request resolves the collection by id or name (`dbased/routes/data.py`), so collection changes apply without re-registering routes. Record validation and SQL (`sqlalchemy.table()` built from the current fields) live in `dbased/records.py`. Each route calls `dbased.rules.allowed()`, which checks the collection's `rules` string and returns `True` until the rule interpreter exists.

Routers are mounted by `include_routers()` in `dbased/server.py`. The admin console router (`dbased/routes/admin/`, prefix `/_`; `__init__.py` includes the `auth.py` and `tasks.py` sub-routers) is only mounted when `config.CONSOLE_ENABLED` is true; that flag is read once, when the module is imported. Admins (`admins` / `admin_sessions`) are separate from users, with their own tokens (`POST /_/auth`, `get_current_admin`). Create one with `poetry run dbased admin create --name N --email E [--data-directory DIR]`.

`default_data_dir()` in `dbased/db.py` is the single source for the `$cwd/data` default — the CLI, the lifespan, and `dbased/migrations/env.py` all use it. `env.py` uses the connection passed in `config.attributes["connection"]` when called from `migrate()`, and otherwise (alembic CLI) opens `$DBASED_DATA_DIR` or the default.

### Tasks

`@task("name", "cron")` (`from dbased import task`) registers a function in `dbased.tasks.registry` and returns it unchanged. Like routers, a task only exists once its module is imported — `dbased/server.py` imports the internal ones (`dbased/tasks/sessions.py`). Cron expressions are evaluated in UTC.

After migrating, the lifespan calls `scheduler.start()` (`dbased/scheduler.py`): `sync()` makes the `tasks` table match the registry (inserts, updates changed crons, deletes unregistered rows, marks interrupted `running` rows `failed`), then one asyncio loop per task sleeps until `next_execution` and calls `run_task()`, which records `running` → `waiting`/`failed`, `last_execution` and the next `next_execution`. A `next_execution` already in the past at startup runs once right away. Sync functions run in a thread; async ones are awaited.

### Adding a model

1. Create `dbased/models/<name>.py` subclassing `dbased.db.Base`.
2. Re-export it from `dbased/models/__init__.py` — `env.py` imports `dbased.models` to populate `Base.metadata`, so an unexported model is invisible to autogenerate.
3. Run `poetry run make migration m="..."` and review the file in `dbased/migrations/versions/`.

## Conventions

### IDs are always short UUIDs

**Every id is a short UUID — never an auto-increment integer.** Short UUIDs are 22-char base57 strings produced by `dbased.ids.new_id()`.

- Primary keys: `id: Mapped[str] = mapped_column(String(LENGTH), primary_key=True, default=new_id)`
- Foreign keys: `String(LENGTH)` referencing the other table's `id`
- Validate ids from outside input with `dbased.ids.is_valid()`; convert with `encode()` / `decode()`

### Datetimes are always timezone-aware UTC

Annotate columns as `Mapped[datetime]` — `Base.type_annotation_map` maps that to `dbased.db.UTCDateTime`, which stores naive UTC in SQLite and returns UTC-aware values. Naive datetimes are rejected on write; use `dbased.db.utcnow()`.

### Config

App settings are class attributes on `Config` in `dbased/config.py`. Access them through the shared instance — `from dbased import config`, then `config.SESSION_CLEANUP_INTERVAL` — and add new settings to `Config` rather than as module constants.

### Migrations

Schema changes always go through Alembic — never `Base.metadata.create_all()`.

- `make migration` diffs against the database in `$DBASED_DATA_DIR` (default `$cwd/data`), which must already be at head. Generated files are formatted by isort/black post-write hooks (`alembic.ini`) and use batch mode for SQLite `ALTER`s.
- `tests/test_migrations.py` fails if models and migrations drift apart.

## Testing notes

- `dbased.server.app` is a module-level global. Tests that run the lifespan (`with TestClient(app)`) must point `app.state.data_dir` at `tmp_path` via `monkeypatch`, or they'll create `./data/system.sqlite`. `TestClient(app)` without `with` skips the lifespan.
- Model tests build their schema with `migrate(engine)` + `SessionLocal.configure(bind=engine)` on a `tmp_path` engine, so they exercise the real migrations.
