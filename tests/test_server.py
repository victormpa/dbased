from click.testing import CliRunner
from fastapi.testclient import TestClient

from dbased.cli import cli
from dbased.server import app


def test_healthy():
    response = TestClient(app).get("/healthy")
    assert response.status_code == 200


def test_ready_after_lifespan():
    with TestClient(app) as client:
        response = client.get("/ready")
    assert response.status_code == 200


def test_not_ready_without_lifespan():
    response = TestClient(app).get("/ready")
    assert response.status_code == 503


def test_server_command(monkeypatch):
    calls = []
    monkeypatch.setattr("uvicorn.run", lambda *args, **kwargs: calls.append((args, kwargs)))

    result = CliRunner().invoke(cli, ["server", "--host", "0.0.0.0", "--port", "9000"])

    assert result.exit_code == 0
    assert calls == [(("dbased.server:app",), {"host": "0.0.0.0", "port": 9000})]
