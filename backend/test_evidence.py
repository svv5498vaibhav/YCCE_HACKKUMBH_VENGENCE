"""Offline provenance checks with synthetic files only."""

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from .main import create_app
from .models import AnalysisRun, Job


def test_read_only_report(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        project = client.post("/api/projects", json={"name": "Provenance test"}).json()

        def upload(name, data):
            return client.post(
                f"/api/projects/{project['id']}/datasets",
                data={"source": "Synthetic fixture", "assembly": "test"},
                files={"file": (name, data)},
            ).json()

        item = upload("fixture.fa", b">test\nNNNNNN\n")
        other = upload("test.csv", b"a,b\n1,2\n")

        def url(key):
            return f"/api/crispr/datasets/{key}/report"

        endpoint = url(item["id"])
        assert client.get(url("missing")).status_code == 404
        assert client.get(url(other["id"])).status_code == 422
        result = client.get(endpoint + "?download=true")
        assert "attachment" in result.headers["content-disposition"]
        data = result.json()
        assert data["dataset"]["integrity"] == "verified"
        assert data["dataset"]["assembly"] == "test"
        assert data["dataset"]["sha256"] == item["sha256"]
        assert data["qc"]["reference_completeness"] == "unverified"
        assert data["qc"]["status"] == "warning"
        assert data["qc"]["summary"] == {
            "records": 1, "molecule": "DNA", "total_length": 6,
            "ambiguous": 6, "duplicates": 0,
        }
        assert all(item["status"] == "unavailable" for item in data["evidence"])
        assert "NNNNNN" not in result.text and "path" not in data["dataset"]
        assert data["comparisons"] == []
        path = next(
            f for f in (tmp_path / "files").iterdir() if f.read_bytes().startswith(b">")
        )
        path.write_bytes(b"modified fixture")
        assert client.get(endpoint).json()["dataset"]["integrity"] == "mismatch"
        path.rename(tmp_path / "moved")
        assert client.get(endpoint).json()["dataset"]["integrity"] == "unavailable"
        client.post("/api/datasets/" + item["id"] + "/archive")
        assert client.get(endpoint).status_code == 404
    engine = create_engine(f"sqlite:///{tmp_path / 'geneark.sqlite3'}")
    with Session(engine) as db:
        assert db.scalar(select(AnalysisRun)) is None
        assert all(j.task == "dataset_qc" for j in db.scalars(select(Job)))
    engine.dispose()
