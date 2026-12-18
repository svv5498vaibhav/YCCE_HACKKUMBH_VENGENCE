"""Explicit integration test against public services. No default database writes."""

import hashlib
import os

import pytest
from fastapi.testclient import TestClient

from .main import create_app


@pytest.mark.skipif(
    os.getenv("GENEARK_ONLINE") != "1", reason="Opt-in live provider check"
)
def test_public_records(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        for provider, kind, query in [
            ("ncbi", "nuccore", "NC_000932.1"),
            ("ncbi", "assembly", "Arabidopsis thaliana"),
            ("gbif", "occurrence", "Capra ibex"),
            ("ena", "read_run", "SRR5674589"),
            ("ensembl", "species", "mouse"),
        ]:
            response = client.get(
                f"/api/sources/{provider}",
                params={"q": query, "kind": kind, "limit": 2},
            )
            assert response.status_code == 200, response.text
            assert response.json()["records"]
        project = client.post(
            "/api/projects", json={"name": "Live source verification"}
        ).json()
        prefix = "/api/projects/" + project["id"]
        response = client.post(
            prefix + "/acquire",
            json={"provider": "ncbi", "kind": "fasta", "q": "NC_000932.1"},
        )
        assert response.status_code == 201, response.text
        dataset = response.json()
        attrs = dataset["attributes"]
        assert attrs["species"] == "Arabidopsis thaliana"
        assert attrs["qc"]["summary"]["total_length"] == 154478
        assert attrs["qc"]["status"] == "valid"
        path = "/api/datasets/" + dataset["id"]
        original = client.get(path + "/download").content
        assert hashlib.sha256(original).hexdigest() == dataset["sha256"]
        result = client.post(
            prefix + "/datasets",
            files={"file": ("NC_000932.1.fasta", original)},
            data={"source": "NCBI", "accession": "NC_000932.1", "molecule": "DNA"},
        )
        assert result.json()["sha256"] == dataset["sha256"]
    with TestClient(create_app(tmp_path)) as client:
        assert client.get(path).json() == dataset
        assert (
            client.post(path + "/validate").json()["attributes"]["qc"]["status"]
            == "valid"
        )
