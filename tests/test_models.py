from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, StatementError

from dbased.db import DATABASE_FILENAME, SessionLocal, UTCDateTime, create_db_engine, get_session, migrate
from dbased.ids import is_valid
from dbased.models import Admin, Collection, CollectionField, CollectionType, FieldType, User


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


def test_create_collection_with_fields(engine):
    with SessionLocal() as session:
        collection = Collection(
            name="posts",
            type=CollectionType.RECORDS,
            fields=[
                CollectionField(name="title", type=FieldType.STRING),
                CollectionField(name="status", type=FieldType.ENUM, options=["draft", "published"]),
            ],
        )
        session.add(collection)
        session.commit()

    with SessionLocal() as session:
        loaded = session.get(Collection, collection.id)
        fields = loaded.fields

    assert is_valid(loaded.id)
    assert loaded.description == ""
    assert loaded.created_at.tzinfo is UTC
    assert [f.name for f in fields] == ["status", "title"]
    assert fields[0].options == ["draft", "published"]
    assert fields[1].options is None
    assert all(f.collection_id == loaded.id for f in fields)


def test_collection_field_name_unique_per_collection(engine):
    with SessionLocal() as session:
        session.add_all(
            [
                Collection(
                    name="a", type=CollectionType.RECORDS, fields=[CollectionField(name="x", type=FieldType.STRING)]
                ),
                Collection(
                    name="b", type=CollectionType.RECORDS, fields=[CollectionField(name="x", type=FieldType.STRING)]
                ),
            ]
        )
        session.commit()

        collection = session.scalar(select(Collection).where(Collection.name == "a"))
        collection.fields.append(CollectionField(name="x", type=FieldType.NUMBER))
        with pytest.raises(IntegrityError):
            session.commit()


def test_delete_collection_deletes_fields(engine):
    with SessionLocal() as session:
        collection = Collection(
            name="posts", type=CollectionType.DOCUMENTS, fields=[CollectionField(name="title", type=FieldType.STRING)]
        )
        session.add(collection)
        session.commit()

        session.delete(collection)
        session.commit()

        assert session.scalars(select(CollectionField)).all() == []
