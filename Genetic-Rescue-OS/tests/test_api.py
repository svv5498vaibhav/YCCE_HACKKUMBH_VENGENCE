import pytest
from fastapi.testclient import TestClient
from pymongo.errors import ConnectionFailure, OperationFailure

from api.config.settings import Settings
from api.main import create_app
from api.routes.placeholders import AREAS
from api.services.database import Database


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(Database, "check", lambda self: "connected")
    settings = Settings(_env_file=None, frontend_url="http://localhost:5173",
                        mongodb_uri="mongodb://127.0.0.1:27017", database_name="test")
    app = create_app(settings)

    @app.get("/validate")
    def validate(count: int):
        return count

    @app.get("/exception")
    def crash():
        raise RuntimeError("private diagnostic")

    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def test_system(client):
    response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "mongodb": "connected"}
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert client.get("/api/version").json() == {
        "name": "Genetic Rescue OS", "version": "0.1.0", "schemaVersion": 1,
    }
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert all(f"/api/{area}" in paths for area in AREAS)


@pytest.mark.parametrize("state", ["disconnected", "setup_failed"])
def test_degraded(client, monkeypatch, state):
    monkeypatch.setattr(Database, "check", lambda self: state)
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "mongodb": state}
    assert client.get("/api/version").status_code == 200


@pytest.mark.parametrize("area", AREAS)
def test_pending(client, area):
    for method, suffix in (("GET", ""), ("POST", "/example")):
        response = client.request(method, f"/api/{area}{suffix}")
        assert response.status_code == 501
        assert response.json()["error"]["code"] == "not_implemented"


def test_error_handlers(client):
    assert client.get("/missing").status_code == 404
    response = client.get("/validate?count=no")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    response = client.get("/exception")
    assert response.status_code == 500
    assert "private diagnostic" not in response.text


def test_db_recovery():
    from unittest.mock import MagicMock

    database = Database(Settings(_env_file=None, mongodb_uri="mongodb://127.0.0.1", database_name="test"))
    try:
        database.db = MagicMock()
        database.db.command.side_effect = [ConnectionFailure(), {}, {}]
        index = database.db.__getitem__.return_value.create_index
        index.side_effect = OperationFailure("denied")
        assert database.check() == "disconnected"
        assert database.check() == "setup_failed"
        index.side_effect = None
        assert database.check() == "connected"
        assert index.call_count == 14
    finally:
        database.close()


def test_dotenv(tmp_path, monkeypatch):
    for name in ("DATABASE_NAME", "MONGODB_URI", "STORAGE_DIR", "GEMINI_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    env = tmp_path / ".env"
    env.write_text("DATABASE_NAME=custom\nMONGODB_URI=\nSTORAGE_DIR=./files\nGEMINI_API_KEY=\n")
    settings = Settings(_env_file=env)
    assert settings.database_name == "custom"
    assert settings.mongodb_uri.get_secret_value() == "mongodb://127.0.0.1:27017"
    assert settings.storage_dir.name == "files"
    assert settings.gemini_api_key is None
