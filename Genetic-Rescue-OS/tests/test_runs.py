import json
import subprocess
from datetime import timedelta
from hashlib import sha256
from pathlib import Path

import pytest
from pydantic import ValidationError

from api.config.settings import Settings
from shared.contracts import AnalysisResult
from test_guest_cases import guests, login
from worker import queue

TEXT = b">synthetic-test\nACGT\n"
PAIR = {"A": ("first.fa", TEXT), "B": ("second.fasta", TEXT)}


@pytest.fixture
def case(guests):
    a, b, db = guests
    headers = login(a)
    other = login(b)
    fields = {"name": "Test", "focalSpecies": "Test species", "studyArea": "Test region"}
    key = a.post("/api/cases", headers=headers, json=fields).json()["caseId"]
    return a, b, db, headers, other, "/api/cases/" + key


def upload(a, path, headers, files=PAIR):
    result = a.post(path + "/files", headers=headers, files=files)
    assert result.status_code == 201, result.text
    return result.json()


def test_private_files(case):
    a, b, db, h, other, path = case
    url = path + "/files"
    assert b.post(url, headers=other, files=PAIR).status_code == 404
    assert b.get(url).status_code == 404
    assert a.post(url, files=PAIR).status_code == 403
    for name, data, code in [("../bad.fa", TEXT, 422), ("unsafe.exe", TEXT, 415),
                             ("bad.fa", b"invalid", 422), ("bad.fa", TEXT * 100, 413),
                             ("bad.fa", TEXT * 1000, 413), ("bad.fa", b"", 422)]:
        result = a.post(url, headers=h, files={**PAIR, "B": (name, data)})
        assert result.status_code == code, result.text
    assert a.post(url, headers=h, files={"A": PAIR["A"]}).status_code == 422
    assert a.post(url, headers=h, json={}).status_code == 415
    assert not db.artifacts.count_documents({})
    pair = upload(a, path, h)
    assert a.get(url).json() == pair
    assert [f["role"] for f in pair["files"]] == ["A", "B"]
    receipt = pair["files"][0]
    assert receipt["sha256"] == sha256(TEXT).hexdigest() and receipt["sizeBytes"] == len(TEXT)
    assert "path" not in receipt and receipt["source"] == "User upload"
    record = db.artifacts.find_one({"artifactId": receipt["artifactId"]})
    assert (a.app.state.settings.storage_dir / record["path"]).read_bytes() == TEXT
    db.artifacts.update_many({}, {"$set": {"expiresAt": queue.now()-timedelta(seconds=1)}})
    queue.purge_expired_inputs(db, a.app.state.settings)
    assert not db.artifacts.count_documents({})
    assert not (a.app.state.settings.storage_dir / record["path"]).exists()


def test_runs(case):
    a, b, db, h, other, path = case
    settings = a.app.state.settings
    pair = upload(a, path, h)
    data = {"pairId": pair["pairId"]}
    url = path + "/runs"
    assert b.post(url, headers=other, json=data).status_code == 404
    assert a.post(url, headers=h, json={**data, "parameters": {"generations": 101}}).status_code == 422
    assert a.post(url, headers=h, json={**data, "datasetIds": ["missing"]}).status_code == 409
    once = {**h, "Idempotency-Key": "first"}
    run = a.post(url, headers=once, json=data)
    assert run.status_code == 202, run.text
    assert a.post(url, headers=once, json=data).json() == run.json()
    assert db.analysisRuns.count_documents({}) == 1
    key = run.json()["runId"]
    status = "/api/runs/" + key
    assert b.get(status).status_code == b.get(status + "/results").status_code == 404
    assert a.get(status).json()["state"] == "queued"
    db.analysisRuns.update_one({"runId": key}, {"$set": {"createdAt": queue.now()-timedelta(seconds=12)}})
    assert "Waiting for a worker" in str(a.get(status).json()["warnings"])
    assert queue.process_one(db, settings, "worker-test")
    frozen = a.get(status).json()
    assert frozen["state"] == "blocked", frozen
    assert frozen["verdict"] == "unevaluated"
    assert frozen["snapshot"]["parameters"]["warmingC"] == [0, 2.5]
    results = a.get(status + "/results?pageSize=2&page=2").json()
    assert results["total"] == 4 and len(results["items"]) == 2
    assert all(item["state"] == "blocked" and item["runId"] == key for item in results["items"])
    assert a.get(status + "/results?module=habitat").json()["total"] == 1
    assert a.get(status + "/results?page=0").status_code == 422
    assert a.post(url, headers={**h, "Idempotency-Key": "rerun"}, json=data).json() != run.json()
    new = upload(a, path, h, {**PAIR, "A": ("first.fa", TEXT + b"A\n")})
    changed = {"pairId": new["pairId"]}
    assert a.post(url, headers=once, json=changed).status_code == 409
    second = a.post(url, headers=h, json=changed).json()["runId"]
    assert second != key
    assert a.get("/api/runs/" + second + "/results").json()["items"] == []
    assert a.get(status).json() == frozen
    assert a.post(url, headers=h, json={**changed, "expectedFingerprint": frozen["fingerprint"]}).status_code == 409


def test_catalog(case):
    a, b, db, h, _, path = case
    root = a.app.state.settings.data_dir
    directory = root / "manifests"
    directory.mkdir(parents=True)
    record = {"datasetId": "pkg", "version": "1", "source": "test", "citation": "test fixture",
              "date": "2026-01-01", "licence": "test only", "units": "K", "region": "Test region",
              "focalSpecies": "Test species", "sha256": sha256(TEXT).hexdigest(),
              "sizeBytes": len(TEXT), "synthetic": True, "file": "fixture.txt"}
    manifest = directory / "pkg.json"
    manifest.write_text(json.dumps(record))
    url = "/api/datasets?caseId=" + path.split("/")[-1]
    assert b.get(url).status_code == 404
    assert a.get(url).json()["items"][0]["status"] == "missing"
    (root / "fixture.txt").write_bytes(TEXT)
    assert a.get(url).json()["items"][0]["status"] == "available"
    pair = upload(a, path, h)
    payload = {"pairId": pair["pairId"], "datasetIds": ["pkg"]}
    response = a.post(path + "/runs", headers=h, json=payload)
    assert response.status_code == 202, response.text
    assert queue.process_one(db, a.app.state.settings, "catalog-worker")
    response_id = response.json()["runId"]
    result = a.get(f"/api/runs/{response_id}/results?module=habitat").json()["items"][0]
    assert result["state"] == "blocked" and "engine" in result["errors"][0]
    manifest.write_text(json.dumps({**record, "focalSpecies": "Other", "version": "2"}))
    assert a.get(url).json()["items"][0]["status"] == "incompatible"
    assert a.post(path + "/runs", headers=h, json=payload).status_code == 409
    status = a.get("/api/runs/" + response.json()["runId"]).json()
    assert status["snapshot"]["datasets"][0]["version"] == "1"
    manifest.write_text(json.dumps({**record, "file": "../outside"}))
    assert a.get(url).json()["items"][0]["status"] == "incompatible"
    manifest.write_text(json.dumps(record))
    (root / "fixture.txt").write_bytes(b"X" * len(TEXT))
    assert a.get(url).json()["items"][0]["status"] == "incompatible"
    manifest.unlink()
    assert a.get(url).json()["items"][0]["status"] == "missing"


def test_lease_and_timeout(case, monkeypatch):
    a, _, db, h, _, path = case
    settings = a.app.state.settings
    settings.worker_max_attempts = 2
    pair = upload(a, path, h)
    a.post(path + "/runs", headers=h, json={"pairId": pair["pairId"]})
    old = queue.claim(db, settings, "one")
    assert not queue.claim(db, settings, "two")
    completed = AnalysisResult(runId=old["runId"], module="genomics", state="complete").model_dump()
    assert queue.commit(db, old, {"results.genomics": completed})
    expired = {"$set": {"leaseUntil": queue.now()-timedelta(seconds=1)}}
    db.analysisRuns.update_one({}, expired)
    new = queue.claim(db, settings, "two")
    assert new["attempts"] == 2 and new["results"]["genomics"] == completed
    assert not queue.commit(db, old, {"state": "complete"})

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("worker", 1)

    monkeypatch.setattr(subprocess, "run", timeout)
    assert queue.invoke(new, "safety", settings).state == "failed"
    db.analysisRuns.update_one({}, expired)
    assert not queue.claim(db, settings, "three")
    assert db.analysisRuns.find_one({})["state"] == "failed"
    assert db.analysisRuns.find_one({})["results"]["genomics"] == completed


def test_environment_and_numbers():
    sample = Path(".env.example")
    keys = {line.split("=")[0].lower() for line in sample.read_text().splitlines() if "=" in line}
    assert keys == set(Settings.model_fields) | {"vite_api_base_url"}
    Settings(_env_file=sample)
    with pytest.raises(ValidationError):
        Settings(storage_dir="./web/public")
    for number in (float("inf"), float("-inf"), float("nan")):
        with pytest.raises(ValidationError):
            AnalysisResult(runId="r1", module="safety", metrics={"nested": [number]})
