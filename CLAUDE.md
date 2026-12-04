# dbased

Python 3.13 project managed with Poetry: a FastAPI server (`dbased serve`) backed by SQLAlchemy + SQLite, plus a Flutter web console in `console/`.

## Layout

- `dbased/cli.py` — Click CLI (`dbased serve --host --port --data-directory`)
- `dbased/server.py` — FastAPI app; lifespan opens the database
- `dbased/db.py` — SQLAlchemy `Base`, engine (`<data-directory>/system.sqlite`, default `$cwd/data`), `migrate()`, `SessionLocal`, `get_session`
- `dbased/migrations/` — Alembic environment and revisions (`versions/`); `alembic.ini` at repo root
- `dbased/models/` — ORM models, one module per model (`user.py`), re-exported from `dbased/models/__init__.py`
- `dbased/ids.py` — short UUID helpers

## Commands

- `make lint` — isort, black, flake8 (line length 120)
- `make test` — pytest with coverage
- `make migration m="describe change"` — autogenerate an Alembic revision

## IDs are always short UUIDs

**Every id is a short UUID — never an auto-increment integer.** Short UUIDs are 22-char base57 strings produced by `dbased.ids.new_id()`.

- Primary keys: `id: Mapped[str] = mapped_column(String(LENGTH), primary_key=True, default=new_id)`
- Foreign keys: `String(LENGTH)` referencing the other table's `id`
- Validate ids from outside input with `dbased.ids.is_valid()`; convert with `encode()` / `decode()`

## Datetimes are always timezone-aware UTC

Annotate columns as `Mapped[datetime]` — `Base.type_annotation_map` maps that to `dbased.db.UTCDateTime`, which stores naive UTC in SQLite and returns UTC-aware values. Naive datetimes are rejected on write; use `dbased.db.utcnow()`.

## Migrations

Schema changes always go through Alembic — never `Base.metadata.create_all()`.

- After changing a model, run `make migration m="..."` and review the file in `dbased/migrations/versions/`. It diffs against the database in `$DBASED_DATA_DIR` (default `$cwd/data`), which must be at head.
- `dbased serve` runs `dbased.db.migrate()` (upgrade to head) on startup.
- `tests/test_migrations.py` fails if models and migrations drift apart.
