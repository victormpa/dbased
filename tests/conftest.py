import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from dbased.auth import create_admin_session, hash_password  # noqa: E402
from dbased.db import SessionLocal  # noqa: E402
from dbased.models import Admin  # noqa: E402
from dbased.server import app  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app.state, "data_dir", tmp_path, raising=False)
    with TestClient(app) as client:
        yield client


@pytest.fixture
def admin_headers(client):
    """Authorization headers for a freshly created admin."""
    with SessionLocal() as db:
        admin = Admin(name="Root", email="root@example.com", password=hash_password("correct horse battery"))
        db.add(admin)
        db.commit()
        token, _ = create_admin_session(db, admin)
    return {"Authorization": f"Bearer {token}"}
