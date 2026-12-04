# dbased

Python 3.13 project managed with Poetry: a FastAPI server (`dbased server`) backed by SQLAlchemy + SQLite, plus a Flutter web console in `console/`.

## Layout

- `dbased/cli.py` — Click CLI (`dbased server --host --port --data-directory`)
- `dbased/server.py` — FastAPI app; lifespan opens the database
- `dbased/db.py` — SQLAlchemy `Base`, engine (`<data-directory>/system.sqlite`, default `$cwd/data`), `SessionLocal`, `get_session`
- `dbased/models/` — ORM models, one module per model (`user.py`), re-exported from `dbased/models/__init__.py`
- `dbased/ids.py` — short UUID helpers

## Commands

- `make lint` — isort, black, flake8 (line length 120)
- `make test` — pytest with coverage

## IDs are always short UUIDs

**Every id is a short UUID — never an auto-increment integer.** Short UUIDs are 22-char base57 strings produced by `dbased.ids.new_id()`.

- Primary keys: `id: Mapped[str] = mapped_column(String(LENGTH), primary_key=True, default=new_id)`
- Foreign keys: `String(LENGTH)` referencing the other table's `id`
- Validate ids from outside input with `dbased.ids.is_valid()`; convert with `encode()` / `decode()`

## Datetimes are always timezone-aware UTC

Annotate columns as `Mapped[datetime]` — `Base.type_annotation_map` maps that to `dbased.db.UTCDateTime`, which stores naive UTC in SQLite and returns UTC-aware values. Naive datetimes are rejected on write; use `dbased.db.utcnow()`.
