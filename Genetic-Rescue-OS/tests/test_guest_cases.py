"""MongoDB integration checks use a private, randomly named test database."""
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient
from pymongo.errors import ServerSelectionTimeoutError

from api.config.settings import Settings
from api.main import create_app
from api.services.guest import COOKIE, session_key

DEMO = {"X-Requested-With": "JudgeDemo", "Origin": "http://localhost:5173"}


@pytest.fixture
def guests(tmp_path):
    name = "gro_tests_" + uuid4().hex
    settings = Settings(database_name=name, frontend_url="http://localhost:5173",
                        max_upload_bytes=1024, storage_dir=tmp_path / "storage", data_dir=tmp_path / "data")
    with MongoClient(settings.mongodb_uri.get_secret_value(), serverSelectionTimeoutMS=1500, tz_aware=True) as db:
        try:
            db.admin.command("ping")
        except ServerSelectionTimeoutError:
            pytest.skip("MongoDB is required for guest integration checks")
        try:
            with TestClient(create_app(settings)) as a, TestClient(create_app(settings)) as b:
                yield a, b, db[name]
        finally:
            db.drop_database(name)


def login(client):
    result = client.post("/api/auth/demo", headers=DEMO)
    assert result.status_code == 201, result.text
    cookie = result.headers["set-cookie"].lower()
    assert all(attr in cookie for attr in ("httponly", "samesite=strict", "max-age=", "path=/api"))
    assert result.headers["cache-control"] == "no-store"
    return {"X-CSRF-Token": result.json()["csrfToken"]}


def test_scoped_cases(guests):
    a, b, db = guests
    h1, h2 = login(a), login(b)
    assert h1 != h2
    assert "projects" not in db.list_collection_names()
    assert a.post("/api/cases", json={"name": "a", "ownerId": "fake"}, headers=h1).status_code == 422
    created = a.post("/api/cases", json={"name": " Draft ", "speciesA": "A"}, headers=h1)
    assert created.status_code == 201
    case = created.json()
    assert case["name"] == "Draft" and case["studyArea"] == "" and "ownerId" not in case
    path = "/api/cases/" + case["caseId"]
    assert b.get("/api/cases").json() == []
    assert b.get(path).status_code == 404
    assert b.patch(path, json={"name": "change"}, headers=h2).status_code == 404
    assert a.patch(path, json={"ownerId": "fake"}, headers=h1).status_code == 422
    assert a.patch(path, json={"studyArea": "Forest"}, headers=h1).status_code == 200
    opened = a.get(path).json()
    assert (opened["name"], opened["speciesA"], opened["studyArea"]) == ("Draft", "A", "Forest")
    assert a.get("/api/cases").json() == [opened]


def test_session_and_csrf(guests):
    a, b, db = guests
    assert a.get("/api/cases").status_code == 401
    assert a.post("/api/auth/demo").status_code == 403
    foreign = {"Origin": "https://example.invalid"}
    assert a.post("/api/auth/demo", headers=DEMO | foreign).status_code == 403
    h1, h2 = login(a), login(b)
    assert a.get("/api/auth/session").json()["csrfToken"] == h1["X-CSRF-Token"]
    for headers in ({}, h2, h1 | foreign):
        assert a.post("/api/cases", json={}, headers=headers).status_code == 403
        assert a.post("/api/auth/logout", headers=headers).status_code == 403
    raw = a.cookies[COOKIE]
    assert db.sessions.find_one({"sessionId": session_key(raw)})
    assert a.post("/api/auth/logout", headers=h1).status_code == 204
    assert a.get("/api/auth/session").status_code == 401
    a.cookies.set(COOKIE, raw)
    assert a.get("/api/cases").status_code == 401
    assert b.get("/api/cases").status_code == 200


def test_expired_before_ttl_cleanup(guests):
    a, _, db = guests
    headers = login(a)
    db.sessions.update_one({"sessionId": session_key(a.cookies[COOKIE])},
                           {"$set": {"expiresAt": datetime.now(UTC) - timedelta(minutes=1)}})
    assert a.get("/api/auth/session").status_code == 401
    assert a.post("/api/cases", headers=headers, json={}).status_code == 401
    assert db.sessions.index_information()["expiresAt_1"]["expireAfterSeconds"] == 0
    assert db.cases.index_information()["expiresAt_1"]["expireAfterSeconds"] == 0
