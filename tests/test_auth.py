from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from dbased.auth import hash_token
from dbased.db import SessionLocal, utcnow
from dbased.models import User, UserSession
from dbased.server import app

PASSWORD = "correct horse battery"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app.state, "data_dir", tmp_path, raising=False)
    with TestClient(app) as client:
        yield client


def signup(client, email="ada@example.com", password=PASSWORD):
    return client.post("/users", json={"name": "Ada", "email": email, "password": password})


def login(client, email="ada@example.com", password=PASSWORD):
    return client.post("/auth", json={"email": email, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_signup(client):
    response = signup(client, email="  Ada@Example.com ")

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "ada@example.com"
    assert "password" not in body


def test_signup_stores_password_hash(client):
    user_id = signup(client).json()["id"]

    with SessionLocal() as db:
        stored = db.get(User, user_id).password
    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored


def test_signup_duplicate_email(client):
    signup(client)
    response = signup(client, email="ADA@example.com")
    assert response.status_code == 409


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "Ada", "email": "ada@example.com", "password": "short"},
        {"name": "Ada", "email": "not-an-email", "password": PASSWORD},
        {"name": "", "email": "ada@example.com", "password": PASSWORD},
        {"email": "ada@example.com", "password": PASSWORD},
    ],
)
def test_signup_validation(client, payload):
    assert client.post("/users", json=payload).status_code == 422


def test_login_stores_only_token_hash(client):
    user_id = signup(client).json()["id"]

    response = login(client, email="ADA@example.com")

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    with SessionLocal() as db:
        user_session = db.scalar(select(UserSession))
    assert user_session.user_id == user_id
    assert user_session.hash == hash_token(body["access_token"])
    assert user_session.active
    assert user_session.expires_at > utcnow()


@pytest.mark.parametrize("email, password", [("ada@example.com", "wrong password"), ("nobody@example.com", PASSWORD)])
def test_login_rejects_bad_credentials(client, email, password):
    signup(client)

    response = login(client, email=email, password=password)

    assert response.status_code == 401
    assert response.json() == {"detail": "invalid email or password"}


def test_me(client):
    user_id = signup(client).json()["id"]
    token = login(client).json()["access_token"]

    response = client.get("/me", headers=bearer(token))

    assert response.status_code == 200
    assert response.json()["id"] == user_id
    assert "password" not in response.json()


@pytest.mark.parametrize("headers", [{}, bearer("garbage"), {"Authorization": "Basic abc"}])
def test_me_rejects_missing_or_invalid_token(client, headers):
    response = client.get("/me", headers=headers)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "change", [{"active": False}, {"expires_at": utcnow() - timedelta(seconds=1)}], ids=["inactive", "expired"]
)
def test_me_rejects_unusable_user_session(client, change):
    signup(client)
    token = login(client).json()["access_token"]
    with SessionLocal() as db:
        user_session = db.scalar(select(UserSession))
        for key, value in change.items():
            setattr(user_session, key, value)
        db.commit()

    assert client.get("/me", headers=bearer(token)).status_code == 401


def test_login_rejects_user_without_password_hash(client):
    with SessionLocal() as db:
        db.add(User(name="Legacy", email="legacy@example.com", password=""))
        db.commit()

    assert login(client, email="legacy@example.com", password="anything").status_code == 401
