from hashlib import sha256

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from .main import create_app
from .models import AnalysisRun, Job, Result, Status


def test_restart(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/health/ready").json()["database"] == "sqlite"
        result = client.post("/api/projects", json={"name": "  Alpine  ", "species": "Test"})
        assert result.status_code == 201
        project = result.json()
        assert project["name"] == "Alpine"
        path = "/api/projects/" + project["id"]
        data = b"test fixture" * 100000
        response = client.post(path + "/datasets", data={"source": "fixture"},
                               files={"file": ("../../test.tif", data)})
        assert response.status_code == 201
        dataset = response.json()
        assert dataset["sha256"] == sha256(data).hexdigest()
        assert dataset["filename"] == "test.tif"
        assert dataset["size_bytes"] == len(data)
        assert "path" not in dataset
        assert next((tmp_path / "files").iterdir()).read_bytes() == data

    with TestClient(create_app(tmp_path)) as client:
        assert client.get(path).json() == project
        assert client.get("/api/projects").json() == [project]
        assert client.get("/api/datasets").json() == [dataset]
    engine = create_engine(f"sqlite:///{tmp_path / 'geneark.sqlite3'}")
    assert set(inspect(engine).get_table_names()) == {
        "projects", "datasets", "jobs", "analysis_runs", "results", "alembic_version"}
    with Session(engine) as db:
        job = Job(project_id=project["id"], dataset_id=dataset["id"], task="test")
        db.add(job)
        db.flush()
        assert job.status == Status.queued
        run = AnalysisRun(job_id=job.id, tool="fixture", tool_version="1",
                          provenance={"input_sha256": dataset["sha256"]})
        db.add(run)
        db.flush()
        result = Result(run_id=run.id, kind="fixture", filename="test.txt",
                        path="fixture", sha256=sha256(b"").hexdigest(), size_bytes=0)
        job.status = Status.completed
        db.add(result)
        db.commit()
        assert db.get(AnalysisRun, result.run_id).provenance["input_sha256"] == dataset["sha256"]
        assert job.status == Status.completed
    engine.dispose()


def test_validation(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        assert client.get("/api/projects/unknown").status_code == 404
        for name in [" ", "x" * 121]:
            assert client.post("/api/projects", json={"name": name}).status_code == 422
        project = client.post("/api/projects", json={"name": "Test"}).json()
        result = client.post(f"/api/projects/{project['id']}/datasets",
                             data={"source": "test"}, files={"file": ("test.vcf", b"")})
        assert result.status_code == 422
        assert not list((tmp_path / "files").iterdir())
        assert client.get("/api/datasets").json() == []
        for origin, code in [("http://localhost:5173", 200), ("https://example.org", 400)]:
            assert client.options("/api/projects", headers={
                "Origin": origin, "Access-Control-Request-Method": "POST"
            }).status_code == code
