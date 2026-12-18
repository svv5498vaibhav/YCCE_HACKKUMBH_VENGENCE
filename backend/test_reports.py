"""Synthetic fixtures for the project report and access boundary."""

import pytest
from fastapi.testclient import TestClient

from . import sequence_tools as tools
from .main import create_app


def test_access(tmp_path):
    with TestClient(create_app(tmp_path, access_key="test-only")) as c:
        assert c.get("/api/projects").status_code == 401
        assert (
            c.post("/session", headers={"X-Workspace-Key": "wrong"}).status_code == 403
        )
        assert c.post("/session", headers={"X-Workspace-Key": "test-only"}).json() == {
            "locked": False
        }
        assert c.get("/api/projects").status_code == 200
        assert (
            c.get("/api/projects", headers={"Host": "outside.invalid"}).status_code
            == 400
        )
        assert (
            c.post(
                "/api/projects",
                headers={"Origin": "https://outside.invalid"},
                json={"name": "foreign"},
            ).status_code
            == 403
        )
        assert not c.get("/api/projects").json()
        assert c.get("/api/projects/unknown/report").status_code == 404


def test_reports(tmp_path):
    with TestClient(create_app(tmp_path)) as c:
        a, b = [
            c.post("/api/projects", json={"name": n}).json()["id"]
            for n in ("synthetic", "other")
        ]
        path = "/api/projects/" + a
        d = c.post(
            path + "/datasets",
            files={"file": ("fixture.fa", b">fixture\nACGTACGTACGTACGTACGTACGT\n")},
            data={"source": "test", "origin": "synthetic"},
        ).json()
        assert c.get(path + "/report").json()["synthetic"]
        assert "DEMO / SYNTHETIC DATA" in c.get(path + "/report?download=true").text
        assert not c.get("/api/projects/" + b + "/report").json()["datasets"]
        assert c.get("/api/crispr/datasets/" + d["id"] + "/report").json()["label"]
        if not tools.version([tools.executable("mafft"), "--version"]):
            pytest.skip("MAFFT missing")
        payload = {
            "project_id": a,
            "reference": {"dataset_id": d["id"]},
            "query": {"fasta": "ACGTACGTACGTACGTACGTACGA"},
        }
        report = c.post("/api/comparisons", json=payload).json()
        assert report["label"] == "DEMO / SYNTHETIC DATA"
        run = c.get(path + "/report").json()["runs"][0]
        assert run["status"] == "completed" and run["synthetic"]
        assert c.get(run["url"]).json()["id"] == report["id"]
        assert not c.get("/api/projects/" + b + "/report").json()["runs"]
        for file in (tmp_path / "files").iterdir():
            if file.read_bytes().startswith(b"{"):
                file.write_bytes(b"damaged")
        run = c.get(path + "/report").json()["runs"][0]
        assert run["status"] == "unavailable" and not run["url"]
