"""Labelled synthetic fixtures for diploid genotype handling and neutral simulations."""

import gzip
import hashlib
import io
import json
import subprocess
import zipfile

import pytest
from fastapi.testclient import TestClient

from . import genotypes as gt
from .inheritance import Cross, Scenario, offspring, probabilities, simulate
from .main import create_app


@pytest.fixture
def panel(tmp_path):
    path = tmp_path / "fixture.vcf"
    path.write_bytes(gt.synthetic(22))
    return gt.parse(path)


def test_mendelian(panel):
    assert probabilities(1, 1) == {"AA": 0.25, "Aa": 0.5, "aa": 0.25}
    assert probabilities(2, 0) == {"AA": 0, "Aa": 1, "aa": 0}
    assert probabilities(-1, 2) is None
    panel.calls = panel.calls.copy()
    panel.calls[0, 0] = -1
    panel.calls[:2, 1] = [0, 2]
    cross = Cross(parents=panel.samples[:2], seed=123)
    child = offspring(panel, cross)
    assert child == offspring(panel, cross)
    assert child["outcomes"][0]["genotype"] is None
    assert child["missing_loci"] == panel.loci[:1]
    assert child["outcomes"][1]["inherited"] == ["A", "G"]
    assert child["offspring"]["heterozygous"] + child["offspring"]["homozygous"] == 95
    assert child != offspring(panel, cross.model_copy(update={"seed": 456}))
    with pytest.raises(ValueError):
        offspring(panel, Cross(parents=panel.samples[:1] * 2))


@pytest.mark.parametrize("generations", [50, 100])
def test_runs(panel, generations):
    req = Scenario(
        founders=panel.samples[:12],
        donors=panel.samples[-2:],
        size=20,
        seed=24,
        replicates=2,
        generations=generations,
    )
    result = simulate(panel, req)
    assert result == simulate(panel, req)
    assert result["donor_crosses"] == 4 and result["realized_parent_fraction"] == 0.1
    for rep in result["replicate_traces"]:
        assert rep["random"][0] == rep["managed"][0]
        assert rep["random"][0]["size"] == 12
        assert len(rep["random"]) == generations + 1
        assert rep["managed"][-1]["size"] == 20
        assert rep["random"][1] != rep["managed"][1]
        assert len(rep["managed"][1]["alt_frequencies"]) == 96
    equal = simulate(panel, req.model_copy(update={"donor_fraction": 0}))
    for a, b in zip(equal["replicate_traces"], result["replicate_traces"], strict=True):
        assert a["random"] == a["managed"] == b["random"]


def test_founders(panel):
    for selected, donors in [
        (panel.samples[:11], []),
        (panel.samples[:6] * 2, []),
        (panel.samples[:12], panel.samples[:1]),
        (panel.samples[:12], []),
    ]:
        with pytest.raises(ValueError):
            simulate(panel, Scenario(founders=selected, donors=donors))
    panel.calls = panel.calls.copy()
    panel.calls[1, 0] = -1
    req = Scenario(founders=panel.samples[:12], donors=panel.samples[-2:], replicates=1)
    assert simulate(panel, req)["excluded_missing"] == 1
    panel.calls[11:] = -1
    with pytest.raises(ValueError, match="Fewer than 12"):
        simulate(panel, req)


def test_input_validation(tmp_path):
    path = tmp_path / "test.vcf"
    raw = gt.synthetic(22).decode()
    lines = raw.splitlines()
    idx = next(i for i, s in enumerate(lines) if not s.startswith("#"))
    row = lines[idx].split("\t")
    for col, bad in [
        (0, "X"),
        (1, "0"),
        (3, "G"),
        (4, "T,G"),
        (8, "DP"),
        (9, "2/0"),
        (9, "1"),
        (9, "1/0/1"),
    ]:
        altered = row.copy()
        altered[col] = bad
        path.write_text(raw.replace(lines[idx], "\t".join(altered)), encoding="utf-8")
        with pytest.raises(ValueError):
            gt.parse(path)
    path.write_text(raw + lines[idx] + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        gt.parse(path)
    path.write_text(raw.replace("DEMO02", "DEMO01"), encoding="utf-8")
    with pytest.raises(ValueError, match="unique"):
        gt.parse(path)
    path.write_text(raw, encoding="utf-8")
    with pytest.raises(ValueError, match="assembly"):
        gt.parse(path, "OTHER")


def test_no_eligible_loci(panel):
    panel.calls = panel.calls.copy()
    panel.calls[0, ::2] = -1
    panel.calls[1, 1::2] = -1
    req = Scenario(founders=panel.samples[:12], donor_fraction=0)
    with pytest.raises(ValueError, match="jointly called"):
        simulate(panel, req)
    child = offspring(panel, Cross(parents=panel.samples[:2]))
    assert child["offspring"]["observed_heterozygosity"] is None
    assert child["offspring"]["missing"] == len(panel.loci)


def test_blocked(tmp_path, monkeypatch):
    with TestClient(create_app(tmp_path)) as client:
        p = client.post("/api/projects", json={"name": "Synthetic"}).json()["id"]
        fasta = client.post(
            f"/api/projects/{p}/datasets",
            data={"source": "test"},
            files={"file": ("test.fa", b">test\nACT\n")},
        ).json()
        assert (
            client.post("/api/population/datasets/" + fasta["id"] + "/qc").status_code
            == 422
        )
        d = client.post(f"/api/projects/{p}/synthetic-panel").json()
        assert d["attributes"]["label"] == gt.SYNTHETIC
        monkeypatch.setenv("PLINK2_BIN", str(tmp_path / "absent"))
        assert (
            client.post("/api/population/datasets/" + d["id"] + "/qc").status_code
            == 503
        )


def test_plink_files_and_reopen(tmp_path):
    if not gt.version():
        pytest.skip("Local PLINK 2 missing")
    raw = gt.synthetic(22)
    lines = raw.decode().splitlines()
    i = next(i for i, s in enumerate(lines) if not s.startswith("#"))
    lines[i] = "\t".join(
        lines[i].split("\t")[:9] + ["0/.", "./."] + lines[i].split("\t")[11:]
    )
    raw = ("\n".join(lines) + "\n").encode()
    with TestClient(create_app(tmp_path)) as c:
        p = c.post("/api/projects", json={"name": "Synthetic fixture"}).json()["id"]
        d = c.post(
            f"/api/projects/{p}/datasets",
            data={"source": "Synthetic fixture", "origin": "observed"},
            files={"file": ("demo.vcf.gz", gzip.compress(raw))},
        ).json()
        result = c.post("/api/population/datasets/" + d["id"] + "/qc")
        assert result.status_code == 201, result.text[:300]
        report = result.json()
        assert report["input"]["label"] == gt.SYNTHETIC
        assert report["results"]["samples"][0]["missing"] == 1
        assert report["results"]["samples"][1]["missing"] == 1
        assert report["results"]["pca"]
        path = "/api/population/runs/" + report["id"]
        ids = report["results"]["eligible"]
        bundle = zipfile.ZipFile(io.BytesIO(c.get(path + "/download/plink").content))
        for name, sha in report["results"]["output_sha256"].items():
            assert hashlib.sha256(bundle.read(name)).hexdigest() == sha
        child = c.post(path + "/offspring", json={"parents": ids[:2]}).json()
        assert child["results"]["offspring"]["missing"] == 1
        assert c.post(path + "/rescue", json={"founders": ids[:10]}).status_code == 422
        rescue = c.post(
            path + "/rescue",
            json={"founders": ids[:12], "donors": ids[-2:], "replicates": 1},
        ).json()
    with TestClient(create_app(tmp_path)) as c:
        uri = "/api/population/runs/" + rescue["id"]
        assert (
            c.get(uri).json()
            == json.loads(c.get(uri + "/download/report").content)
            == rescue
        )
        c.post("/api/datasets/" + d["id"] + "/archive")
        assert c.post(path + "/offspring", json={"parents": ids[:2]}).status_code == 404


def test_bcf(tmp_path):
    if not gt.version():
        pytest.skip("Local PLINK 2 missing")
    (tmp_path / "fixture.vcf").write_bytes(gt.synthetic(9))
    subprocess.run(
        [
            gt.binary(),
            "--vcf",
            "fixture.vcf",
            "--export",
            "bcf",
            "--out",
            "fixture",
            "--silent",
        ],
        check=True,
        cwd=tmp_path,
    )
    with TestClient(create_app(tmp_path)) as c:
        p = c.post("/api/projects", json={"name": "Synthetic fixture"}).json()["id"]
        d = c.post(
            f"/api/projects/{p}/datasets",
            data={"source": "Synthetic test", "origin": "synthetic"},
            files={"file": ("test.bcf", (tmp_path / "fixture.bcf").read_bytes())},
        )
        assert d.status_code == 201, d.text[:200]
        r = c.post("/api/population/datasets/" + d.json()["id"] + "/qc")
        assert r.status_code == 201, r.text[:200]
        assert len(r.json()["results"]["samples"]) == 24
