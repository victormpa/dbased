import pytest
from click.testing import CliRunner
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from dbased import config
from dbased.cli import cli
from dbased.db import DATABASE_FILENAME, create_db_engine
from dbased.server import app


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(app.state, "data_dir", tmp_path, raising=False)
    return tmp_path


def test_healthy():
    response = TestClient(app).get("/healthy")
    assert response.status_code == 200


def test_ready_after_lifespan(data_dir):
    with TestClient(app) as client:
        response = client.get("/ready")
    assert response.status_code == 200
    assert (data_dir / DATABASE_FILENAME).exists()

    engine = create_db_engine(data_dir)
    assert "users" in inspect(engine).get_table_names()
    engine.dispose()


def test_not_ready_without_lifespan():
    response = TestClient(app).get("/ready")
    assert response.status_code == 503


def test_serve_command(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr("uvicorn.run", lambda *args, **kwargs: calls.append((args, kwargs)))
    monkeypatch.setattr(app.state, "data_dir", None, raising=False)

    result = CliRunner().invoke(
        cli, ["serve", "--host", "0.0.0.0", "--port", "9000", "--data-directory", str(tmp_path / "db")]
    )

    assert result.exit_code == 0
    [(args, kwargs)] = calls
    assert args == (app,)
    assert kwargs["host"] == "0.0.0.0"
    assert kwargs["port"] == 9000
    assert kwargs["log_config"]["loggers"]["dbased"]["handlers"] == ["default"]
    assert app.state.data_dir == (tmp_path / "db").resolve()


def test_serve_command_default_data_directory(monkeypatch, tmp_path):
    monkeypatch.setattr("uvicorn.run", lambda *args, **kwargs: None)
    monkeypatch.setattr(app.state, "data_dir", None, raising=False)
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(cli, ["serve"])

    assert result.exit_code == 0
    assert app.state.data_dir == (tmp_path / "data").resolve()


@pytest.mark.parametrize(
    "args, initial, expected",
    [(["--no-console"], True, False), (["--console"], False, True), ([], False, False)],
    ids=["no-console", "console", "unset"],
)
def test_serve_console_flag(monkeypatch, tmp_path, args, initial, expected):
    monkeypatch.setattr("uvicorn.run", lambda *args, **kwargs: None)
    monkeypatch.setattr(app.state, "data_dir", None, raising=False)
    monkeypatch.setattr(config, "CONSOLE_ENABLED", initial)

    result = CliRunner().invoke(cli, ["serve", "--data-directory", str(tmp_path), *args])

    assert result.exit_code == 0
    assert config.CONSOLE_ENABLED is expected
