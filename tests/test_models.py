from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError, StatementError

from dbased.db import DATABASE_FILENAME, SessionLocal, UTCDateTime, create_db_engine, get_session, migrate
from dbased.ids import is_valid
from dbased.models import Admin, User


@pytest.fixture
def engine(tmp_path):
    engine = create_db_engine(tmp_path / "data")
    migrate(engine)
    SessionLocal.configure(bind=engine)
    yield engine
    engine.dispose()


def test_database_file_created(tmp_path, engine):
    assert (tmp_path / "data" / DATABASE_FILENAME).exists()


def test_create_user(engine):
    with SessionLocal() as session:
        user = User(name="Ada", email="ada@example.com", password="hash")
        session.add(user)
        session.commit()

    assert is_valid(user.id)
    assert user.created_at is not None
    assert user.updated_at >= user.created_at


def test_create_admin(engine):
    with SessionLocal() as session:
        admin = Admin(name="Root", email="root@example.com", password="hash")
        session.add(admin)
        session.commit()

    with SessionLocal() as session:
        loaded = session.get(Admin, admin.id)

    assert is_valid(loaded.id)
    assert loaded.created_at.tzinfo is UTC
    assert loaded.updated_at >= loaded.created_at


def test_admin_email_unique(engine):
    with SessionLocal() as session:
        session.add_all(
            [
                Admin(name="A", email="same@example.com", password="hash"),
                Admin(name="B", email="same@example.com", password="hash"),
            ]
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_update_bumps_updated_at(engine):
    with SessionLocal() as session:
        user = User(name="Ada", email="ada@example.com", password="hash")
        session.add(user)
        session.commit()
        created_at = user.created_at

        user.name = "Ada Lovelace"
        session.commit()

    assert user.updated_at > created_at
    assert user.created_at == created_at


def test_email_unique(engine):
    with SessionLocal() as session:
        session.add_all(
            [
                User(name="A", email="same@example.com", password="hash"),
                User(name="B", email="same@example.com", password="hash"),
            ]
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_get_session(engine):
    session = next(get_session())
    assert session.query(User).count() == 0


def test_timestamps_are_utc_aware_after_reload(engine):
    with SessionLocal() as session:
        user = User(name="Ada", email="ada@example.com", password="hash")
        session.add(user)
        session.commit()

    with SessionLocal() as session:
        loaded = session.get(User, user.id)

    assert loaded.created_at.tzinfo is UTC
    assert loaded.created_at == user.created_at
    assert loaded.updated_at.tzinfo is UTC


def test_aware_datetimes_are_normalized_to_utc(engine):
    local = datetime(2026, 1, 1, 12, tzinfo=timezone(timedelta(hours=-3)))
    with SessionLocal() as session:
        user = User(name="Ada", email="ada@example.com", password="hash", created_at=local)
        session.add(user)
        session.commit()

    with SessionLocal() as session:
        assert session.get(User, user.id).created_at == datetime(2026, 1, 1, 15, tzinfo=UTC)


def test_naive_datetimes_are_rejected(engine):
    with SessionLocal() as session:
        session.add(User(name="Ada", email="ada@example.com", password="hash", created_at=datetime(2026, 1, 1)))
        with pytest.raises(StatementError):
            session.commit()


def test_utc_datetime_passes_through_none():
    column_type = UTCDateTime()
    assert column_type.process_bind_param(None, None) is None
    assert column_type.process_result_value(None, None) is None
