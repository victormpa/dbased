import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

import dbased.tasks
from dbased import scheduler, task
from dbased.db import SessionLocal, create_db_engine, migrate, utcnow
from dbased.models import Admin, AdminSession, Task, TaskStatus, User, UserSession
from dbased.server import app
from dbased.tasks import RegisteredTask
from dbased.tasks.sessions import cleanup_admin_sessions, cleanup_sessions


@pytest.fixture
def registry(monkeypatch):
    registry = {}
    monkeypatch.setattr(dbased.tasks, "registry", registry)
    return registry


@pytest.fixture
def engine(tmp_path):
    engine = create_db_engine(tmp_path / "data")
    migrate(engine)
    SessionLocal.configure(bind=engine)
    yield engine
    engine.dispose()


def get_row(name):
    with SessionLocal() as session:
        return session.scalar(select(Task).where(Task.name == name))


def test_task_registers_and_returns_function(registry):
    def ping():
        return "pong"

    assert task("ping", "*/5 * * * *")(ping) is ping
    assert registry["ping"] == RegisteredTask("ping", "*/5 * * * *", ping)
    assert ping() == "pong"


def test_task_rejects_invalid_cron(registry):
    with pytest.raises(ValueError, match="invalid cron"):
        task("ping", "not a cron")


def test_task_rejects_duplicate_name(registry):
    task("ping", "* * * * *")(lambda: None)
    with pytest.raises(ValueError, match="already registered"):
        task("ping", "* * * * *")


def test_next_run_is_utc():
    after = datetime(2026, 1, 1, 10, 7, tzinfo=UTC)
    assert scheduler.next_run("0 * * * *", after) == datetime(2026, 1, 1, 11, 0, tzinfo=UTC)


def test_sync_inserts_new_task(registry, engine):
    task("ping", "* * * * *")(lambda: None)
    with SessionLocal() as session:
        scheduler.sync(session)

    row = get_row("ping")
    assert row.cron == "* * * * *"
    assert row.status == TaskStatus.NEW
    assert row.last_execution is None
    assert utcnow() < row.next_execution <= utcnow() + timedelta(minutes=1)


def test_sync_deletes_unregistered_task(registry, engine):
    with SessionLocal() as session:
        session.add(Task(name="gone", cron="* * * * *"))
        session.commit()
        scheduler.sync(session)

    assert get_row("gone") is None


def test_sync_updates_changed_cron(registry, engine):
    stale = utcnow() - timedelta(days=1)
    with SessionLocal() as session:
        session.add(Task(name="ping", cron="0 0 * * *", next_execution=stale))
        session.commit()
    task("ping", "* * * * *")(lambda: None)
    with SessionLocal() as session:
        scheduler.sync(session)

    row = get_row("ping")
    assert row.cron == "* * * * *"
    assert row.next_execution > utcnow()


def test_sync_keeps_missed_execution_and_fails_interrupted_run(registry, engine, caplog):
    missed = utcnow() - timedelta(hours=1)
    with SessionLocal() as session:
        session.add(Task(name="ping", cron="* * * * *", status=TaskStatus.RUNNING, next_execution=missed))
        session.commit()
    task("ping", "* * * * *")(lambda: None)
    with caplog.at_level("INFO", logger="dbased.scheduler"), SessionLocal() as session:
        scheduler.sync(session)

    row = get_row("ping")
    assert row.status == TaskStatus.FAILED
    assert abs(row.next_execution - missed) < timedelta(seconds=1)
    assert (
        "Task ping was still running when the server stopped (started unknown); marking it failed." in caplog.messages
    )
    assert any(m.startswith("Task ping missed its run at ") for m in caplog.messages)


@pytest.mark.parametrize("is_async", [False, True], ids=["sync", "async"])
def test_run_task_success(registry, engine, is_async):
    calls = []
    if is_async:

        async def ping():
            calls.append(get_row("ping").status)

    else:

        def ping():
            calls.append(get_row("ping").status)

    task("ping", "* * * * *")(ping)
    with SessionLocal() as session:
        scheduler.sync(session)
    asyncio.run(scheduler.run_task(registry["ping"]))

    row = get_row("ping")
    assert calls == [TaskStatus.RUNNING]
    assert row.status == TaskStatus.WAITING
    assert row.last_execution <= utcnow()
    assert row.next_execution > utcnow()


def test_run_task_failure(registry, engine, caplog):
    @task("boom", "* * * * *")
    def boom():
        raise RuntimeError("boom")

    with SessionLocal() as session:
        scheduler.sync(session)
    with caplog.at_level("INFO", logger="dbased.scheduler"):
        asyncio.run(scheduler.run_task(registry["boom"]))

    row = get_row("boom")
    assert row.status == TaskStatus.FAILED
    assert row.last_execution is not None
    assert row.next_execution > utcnow()
    record = caplog.records[-1]
    assert record.levelname == "ERROR"
    assert record.getMessage().startswith("Task boom failed after ")
    assert isinstance(record.exc_info[1], RuntimeError)


def test_run_task_logs_success(registry, engine, caplog):
    task("ping", "* * * * *")(lambda: None)
    with SessionLocal() as session:
        scheduler.sync(session)
    with caplog.at_level("INFO", logger="dbased.scheduler"):
        asyncio.run(scheduler.run_task(registry["ping"]))

    assert caplog.messages[0] == "Running task ping."
    assert caplog.messages[1].startswith("Task ping finished in ")
    assert "next run at" in caplog.messages[1]


def test_loop_logs_crash(registry, engine, monkeypatch, caplog):
    task("ping", "* * * * *")(lambda: None)
    with SessionLocal() as session:
        scheduler.sync(session)
        session.execute(Task.__table__.update().values(next_execution=utcnow()))
        session.commit()

    async def broken(registered):
        raise RuntimeError("db down")

    monkeypatch.setattr(scheduler, "run_task", broken)
    with caplog.at_level("ERROR", logger="dbased.scheduler"), pytest.raises(RuntimeError):
        asyncio.run(scheduler._loop(registry["ping"]))
    assert caplog.messages == ["Scheduler loop for task ping crashed; it won't run again until restart."]


def test_loop_runs_missed_task_immediately(registry, engine, caplog):
    calls = []
    task("ping", "0 0 1 1 *")(lambda: calls.append(1))
    with SessionLocal() as session:
        session.add(Task(name="ping", cron="0 0 1 1 *", next_execution=utcnow() - timedelta(minutes=5)))
        session.commit()

    async def run():
        handles = await scheduler.start()
        for _ in range(100):
            if calls:
                break
            await asyncio.sleep(0.01)
        await scheduler.stop(handles)

    with caplog.at_level("INFO", logger="dbased.scheduler"):
        asyncio.run(run())
    assert calls == [1]
    assert "Scheduler started with 1 task(s): ping." in caplog.messages
    assert caplog.messages[-1] == "Scheduler stopped."
    assert get_row("ping").status == TaskStatus.WAITING


@pytest.fixture
def sessions(engine):
    now = utcnow()
    with SessionLocal() as session:
        user = User(name="Ada", email="ada@example.com", password="hash")
        admin = Admin(name="Root", email="root@example.com", password="hash")
        session.add_all([user, admin])
        session.flush()
        session.add_all(
            [
                UserSession(user_id=user.id, hash="u-valid", expires_at=now + timedelta(days=1)),
                UserSession(user_id=user.id, hash="u-expired", expires_at=now - timedelta(seconds=1)),
                UserSession(user_id=user.id, hash="u-inactive", expires_at=now + timedelta(days=1), active=False),
                AdminSession(admin_id=admin.id, hash="a-valid", expires_at=now + timedelta(days=1)),
                AdminSession(admin_id=admin.id, hash="a-expired", expires_at=now - timedelta(seconds=1)),
                AdminSession(admin_id=admin.id, hash="a-inactive", expires_at=now + timedelta(days=1), active=False),
            ]
        )
        session.commit()


def session_hashes(model):
    with SessionLocal() as session:
        return sorted(session.scalars(select(model.hash)))


def test_cleanup_sessions(sessions, caplog):
    with caplog.at_level("INFO", logger="dbased.tasks.sessions"):
        cleanup_sessions()
        cleanup_sessions()

    assert session_hashes(UserSession) == ["u-valid"]
    assert session_hashes(AdminSession) == ["a-expired", "a-inactive", "a-valid"]
    assert caplog.messages == [
        "Deleted 2 user session(s) that were expired or inactive.",
        "No expired or inactive user sessions to delete.",
    ]


def test_cleanup_admin_sessions(sessions, caplog):
    with caplog.at_level("INFO", logger="dbased.tasks.sessions"):
        cleanup_admin_sessions()
        cleanup_admin_sessions()

    assert session_hashes(AdminSession) == ["a-valid"]
    assert session_hashes(UserSession) == ["u-expired", "u-inactive", "u-valid"]
    assert caplog.messages == [
        "Deleted 2 admin session(s) that were expired or inactive.",
        "No expired or inactive admin sessions to delete.",
    ]


def test_lifespan_syncs_internal_tasks(tmp_path, monkeypatch):
    monkeypatch.setattr(app.state, "data_dir", tmp_path, raising=False)
    with TestClient(app):
        rows = [get_row("cleanup_sessions"), get_row("cleanup_admin_sessions")]
    for row in rows:
        assert row.cron == "0 * * * *"
        assert row.next_execution > utcnow()
