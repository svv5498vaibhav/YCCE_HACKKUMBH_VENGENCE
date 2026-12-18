"""Synthetic alignment test cases. No biological observations."""

import hashlib
import json
import random
import subprocess

import pytest
from fastapi.testclient import TestClient

from . import sequence_tools as tools
from .alignment import compare, parse_alignment
from .main import create_app


@pytest.mark.parametrize(
    "rows,expected,position",
    [
        (["ACGT", "ACGT"], None, None),
        (["ACGT", "AGGT"], "SNP candidate", 2),
        (["A--CG", "ATTCG"], "insertion", None),
        (["ATTCG", "A--CG"], "deletion", 2),
    ],
)
def test_known_alignment(rows, expected, position):
    parsed = parse_alignment(
        f">reference\n{rows[0]}\n>query\n{rows[1]}\n",
        [s.replace("-", "") for s in rows],
    )
    stats, events = compare(parsed)
    if not expected:
        assert (
            stats["identity_percent"] == 100
            and stats["variable_columns"] == 0
            and not events
        )
        return
    assert len(events) == 1
    assert events[0]["kind"] == expected and events[0]["start"] == 2
    assert events[0]["reference_record_position"] == position
    if "SNP" in expected:
        assert stats["identity_percent"] == 75
    else:
        assert events[0]["end"] == 3
        assert stats["gap_columns"] == stats["variable_columns"] == 2


def test_uncertainty_and_protein():
    assert compare(["AUUG", "AUUG"])[0]["identity_percent"] == 100
    stats, events = compare(["A-NC", "ATAC"])
    assert stats["ambiguous_columns"] == 1 and events[-1]["evidence"] == "uncertain"
    assert compare(["-AG", "AAG"])[1][0]["evidence"] == "uncertain"
    stats, events = compare(["MIL", "MLL"], True)
    assert stats["similarity_percent"] == 100 and stats["identity_percent"] < 100
    assert events[0]["kind"] == "substitution"
    with pytest.raises(ValueError):
        parse_alignment(">reference\nACG\n>query\nACC\n", ["ACA", "ACC"])


@pytest.fixture
def workspace(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        project = client.post(
            "/api/projects", json={"name": "Synthetic alignment test"}
        ).json()
        yield client, project["id"]


def submit(client, project, ref, query, **args):
    return client.post(
        "/api/comparisons",
        json={"project_id": project, "reference": ref, "query": query, **args},
    )


def test_blocked_and_invalid(workspace, monkeypatch, tmp_path):
    client, project = workspace
    monkeypatch.setenv("MAFFT_BIN", str(tmp_path / "missing"))
    assert not client.get("/api/comparisons/tools").json()["mafft"]
    good = {"fasta": "AGCT"}
    assert submit(client, project, good, good).status_code == 503
    for bad in [
        {"fasta": "A?"},
        {"fasta": "  "},
        {"fasta": ">a\nAG\n>b\nAC"},
        {"fasta": "A" * 10001},
        {"fasta": "MIL", "molecule": "protein"},
        {"fasta": "AGCT", "start": 5},
        {"fasta": "AGCT", "reverse": True},
    ]:
        assert submit(client, project, good, bad).status_code == 422
    assert not client.get("/api/datasets").json()


@pytest.mark.parametrize("timeout", [False, True])
def test_failure(workspace, monkeypatch, timeout):
    client, project = workspace
    monkeypatch.setattr(tools, "version", lambda command: "test version")

    def fail(args, *other):
        if timeout:
            raise subprocess.TimeoutExpired(args, 90, stderr=b"test timeout")
        return subprocess.CompletedProcess(args, 3, "", "test error")

    monkeypatch.setattr(tools, "invoke", fail)
    row = submit(client, project, {"fasta": "ACGT"}, {"fasta": "ACGT"}).json()
    assert row["status"] == "failed" and row["provenance"]["stderr"].startswith("test")
    assert (
        client.get("/api/comparisons/" + row["id"] + "/download/alignment").status_code
        == 404
    )


def test_annotation_and_blast_evidence(monkeypatch, tmp_path):
    # Controlled parser examples only. Neither optional executable is needed.
    _stats, events = compare(["AGT", "ACT"])
    event = events[0]
    event["reference_record_position"] = 12
    fasta = tmp_path / "fixture.fa"
    fasta.write_text(">test\nAAAGTC\n")
    predictor = tmp_path / "predictor"
    predictor.write_text("synthetic fixture")
    monkeypatch.setattr(
        tools,
        "annotation_config",
        lambda: ((["test"], "fixture", tmp_path, fasta, predictor, "test"), None),
    )

    def fake(args, directory):
        assert "test\t4\t.\tG\tC" in (directory / "candidates.vcf").read_text()
        ann = "C|synonymous_variant|LOW" + "|" * 13
        return subprocess.CompletedProcess(
            args, 0, "test\t4\t.\tG\tC\t.\tPASS\tANN=" + ann, ""
        )

    monkeypatch.setattr(tools, "invoke", fake)
    assert tools.annotate(tmp_path, "AGT", "other", events, 11)["status"] == "blocked"
    assert tools.annotate(tmp_path, "AGT", "fixture", events, 11)["annotated"] == 1
    assert event["consequences"][0]["terms"] == ["synonymous_variant"]
    monkeypatch.setattr(tools, "version", lambda command: "fixture")
    monkeypatch.setattr(
        tools,
        "invoke",
        lambda *args: subprocess.CompletedProcess(
            [], 0, "100\t100\t0.02\t12\t1\t3\t1\t3\tACT\tACT", ""
        ),
    )
    hit = tools.blast(tmp_path, ["ACT", "ACT"], False)
    assert hit["hit"]["qcovhsp"] == "100" and hit["status"] == "possible homolog"


def test_real_mafft(tmp_path):
    if not tools.version([tools.executable("mafft"), "--version"]):
        pytest.skip("MAFFT is not installed")
    rng = random.Random(6709)
    ref = "".join(rng.choices("ACGT", k=97))
    alt = ref[:40] + ("T" if ref[40] != "T" else "A") + ref[41:]
    with TestClient(create_app(tmp_path)) as client:
        p = client.post("/api/projects", json={"name": "Synthetic test"}).json()["id"]
        report = submit(client, p, {"fasta": ref}, {"fasta": alt}, annotate=True).json()
        assert report["status"] == "completed", report
        assert report["statistics"]["variable_columns"] == 1
        assert report["differences"][0]["start"] == 41
        assert report["annotation"]["status"] == "blocked"
        path = "/api/comparisons/" + report["id"]
    with TestClient(create_app(tmp_path)) as client:
        again = client.get(path).json()
        assert again["differences"] == report["differences"]
        assert (
            client.get("/api/comparisons?project_id=" + p).json()[0]["id"]
            == report["id"]
        )
        raw = client.get(path + "/download/alignment").content
        assert hashlib.sha256(raw).hexdigest() == report["alignment_sha256"]
        assert json.loads(client.get(path + "/download/report").content) == report
        left, right = [
            {"dataset_id": d["dataset_id"], "start": 11, "end": 80}
            for d in report["provenance"]["inputs"]
        ]
        new = submit(client, p, left, right).json()
        assert new["differences"][0]["reference_record_position"] == 41
        assert new["differences"][0]["start"] == 31
        longer = {"fasta": ref[:45] + "ACG" + ref[45:]}
        for before, after, kind in [
            ({"fasta": ref}, longer, "insertion"),
            (longer, {"fasta": ref}, "deletion"),
        ]:
            actual = submit(client, p, before, after).json()
            assert actual["statistics"]["gap_columns"] == 3
            assert actual["differences"][0]["kind"] == kind
        second_project = client.post(
            "/api/projects", json={"name": "Other synthetic test"}
        ).json()["id"]
        assert submit(client, second_project, left, right).status_code == 422
        saved = tmp_path / "files"
        result_file = next(file for file in saved.iterdir() if file.read_bytes() == raw)
        result_file.write_bytes(b"tampered test fixture")
        assert client.get(path + "/download/alignment").status_code == 409
        client.post("/api/datasets/" + left["dataset_id"] + "/archive")
        assert submit(client, p, left, right).status_code == 422
        protein = {"fasta": "MQLTIWGTKL", "molecule": "protein"}
        assert (
            submit(client, p, protein, protein).json()["statistics"]["identity_percent"]
            == 100
        )
