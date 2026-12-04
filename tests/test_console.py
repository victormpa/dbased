from datetime import timedelta
from typing import Annotated

import pytest
from click.testing import CliRunner
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from dbased import config
from dbased.auth import get_current_admin, hash_password, hash_token
from dbased.cli import cli
from dbased.db import SessionLocal, create_db_engine, utcnow
from dbased.models import Admin, AdminSession
from dbased.server import app, include_routers

PASSWORD = "correct horse battery"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app.state, "data_dir", tmp_path, raising=False)
    with TestClient(app) as client:
        yield client


def add_admin(email="root@example.com", password=PASSWORD):
    with SessionLocal() as db:
        admin = Admin(name="Root", email=email, password=hash_password(password))
        db.add(admin)
        db.commit()
    return admin


def login(client, email="root@example.com", password=PASSWORD):
    return client.post("/_/auth", json={"email": email, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_console_stub(client):
    response = client.get("/_/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")


def test_login_stores_only_token_hash(client):
    admin = add_admin()

    response = login(client, email="ROOT@example.com")

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    with SessionLocal() as db:
        admin_session = db.scalar(select(AdminSession))
    assert admin_session.admin_id == admin.id
    assert admin_session.hash == hash_token(body["access_token"])
    assert admin_session.active
    assert admin_session.expires_at > utcnow()


@pytest.mark.parametrize("email, password", [("root@example.com", "wrong password"), ("nobody@example.com", PASSWORD)])
def test_login_rejects_bad_credentials(client, email, password):
    add_admin()

    response = login(client, email=email, password=password)

    assert response.status_code == 401
    assert response.json() == {"detail": "invalid email or password"}


def test_users_and_admins_are_separate(client):
    client.post("/users", json={"name": "Ada", "email": "ada@example.com", "password": PASSWORD})
    add_admin()

    assert login(client, email="ada@example.com").status_code == 401
    assert client.post("/auth", json={"email": "root@example.com", "password": PASSWORD}).status_code == 401

    admin_token = login(client).json()["access_token"]
    assert client.get("/me", headers=bearer(admin_token)).status_code == 401


@pytest.fixture
def admin_client(client):
    """A client for a throwaway app with a route guarded by `get_current_admin`."""
    guarded = FastAPI()

    @guarded.get("/whoami")
    def whoami(admin: Annotated[Admin, Depends(get_current_admin)]):
        return {"id": admin.id}

    return TestClient(guarded)


def test_get_current_admin(client, admin_client):
    admin = add_admin()
    token = login(client).json()["access_token"]

    response = admin_client.get("/whoami", headers=bearer(token))

    assert response.status_code == 200
    assert response.json() == {"id": admin.id}


def test_get_current_admin_rejects_user_token(client, admin_client):
    client.post("/users", json={"name": "Ada", "email": "ada@example.com", "password": PASSWORD})
    user_token = client.post("/auth", json={"email": "ada@example.com", "password": PASSWORD}).json()["access_token"]

    assert admin_client.get("/whoami", headers=bearer(user_token)).status_code == 401
    assert admin_client.get("/whoami").status_code == 401


@pytest.mark.parametrize(
    "change", [{"active": False}, {"expires_at": utcnow() - timedelta(seconds=1)}], ids=["inactive", "expired"]
)
def test_get_current_admin_rejects_unusable_session(client, admin_client, change):
    add_admin()
    token = login(client).json()["access_token"]
    with SessionLocal() as db:
        admin_session = db.scalar(select(AdminSession))
        for key, value in change.items():
            setattr(admin_session, key, value)
        db.commit()

    assert admin_client.get("/whoami", headers=bearer(token)).status_code == 401


def test_list_tasks(client):
    add_admin()
    token = login(client).json()["access_token"]

    response = client.get("/_/tasks", headers=bearer(token))

    assert response.status_code == 200
    tasks = response.json()
    assert [t["name"] for t in tasks] == ["cleanup_admin_sessions", "cleanup_sessions"]
    assert tasks[0].keys() == {"id", "name", "cron", "status", "last_execution", "next_execution"}
    assert tasks[0]["cron"] == "0 * * * *"
    assert tasks[0]["status"] == "new"
    assert tasks[0]["last_execution"] is None


def test_list_tasks_requires_admin(client):
    client.post("/users", json={"name": "Ada", "email": "ada@example.com", "password": PASSWORD})
    user_token = client.post("/auth", json={"email": "ada@example.com", "password": PASSWORD}).json()["access_token"]

    assert client.get("/_/tasks").status_code == 401
    assert client.get("/_/tasks", headers=bearer(user_token)).status_code == 401


def test_console_disabled(monkeypatch):
    monkeypatch.setattr(config, "CONSOLE_ENABLED", False)
    disabled = FastAPI()

    include_routers(disabled)

    client = TestClient(disabled)
    assert client.get("/_/").status_code == 404
    assert client.post("/_/auth", json={"email": "root@example.com", "password": PASSWORD}).status_code == 404


def create_admin(tmp_path, email="Root@Example.com", password=PASSWORD):
    return CliRunner().invoke(
        cli,
        ["admin", "create", "--name", "Root", "--email", email, "--data-directory", str(tmp_path)],
        input=f"{password}\n{password}\n",
    )


def test_cli_create_admin(tmp_path):
    result = create_admin(tmp_path)

    assert result.exit_code == 0, result.output
    engine = create_db_engine(tmp_path)
    SessionLocal.configure(bind=engine)
    with SessionLocal() as db:
        admin = db.scalar(select(Admin))
    engine.dispose()
    assert admin.email == "root@example.com"
    assert admin.password.startswith("$argon2id$")
    assert admin.id in result.output


def test_cli_create_admin_duplicate_email(tmp_path):
    create_admin(tmp_path)

    result = create_admin(tmp_path, email="root@example.com")

    assert result.exit_code == 1
    assert "email already registered" in result.output


@pytest.mark.parametrize("email, password", [("not-an-email", PASSWORD), ("root@example.com", "short")])
def test_cli_create_admin_validation(tmp_path, email, password):
    result = create_admin(tmp_path, email=email, password=password)

    assert result.exit_code == 2
    assert not (tmp_path / "system.sqlite").exists()
