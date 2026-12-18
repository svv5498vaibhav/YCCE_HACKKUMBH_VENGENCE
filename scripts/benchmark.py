"""Measure isolated GeneArk requests. Only known public fixtures are eligible."""

import hashlib
import os
import platform
import random
import secrets
import subprocess
import time
from importlib import metadata

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from backend.config import ROOT
from backend.main import create_app
from backend.qc import now

from . import check_tools

FIXTURES = {
    "arabidopsis-panel.vcf": "e1f8761bc9e2ffa70591dbfee662826899a91271a3b01b26e67de06b95f906fe",
    "alps-bio_1.tif": "5d28a5d5cc3902b0dacff783c75ed780f495bafdfEababb57cbb4c478b25cfec".lower(),
    "alps-bio_12.tif": "d038c12188698c7abe4c5104d92b5742792a641d5786e16bc5c5d8e68ebcabd1",
    "alps-elev.tif": "a25a21fca806be6b22d44a6af999bdfc63c6e509f9a368f6fb2eaed7e7d0ad0c",
}
VCF = "https://raw.githubusercontent.com/frankvogt/vcf2gwas/7ec51cefb9ca34ea8b5071a29452c5b5f750eb49/vcf2gwas/input/example.vcf.gz"
CLIMATE = "https://geodata.ucdavis.edu/climate/worldclim/2_1/base/"


def fixture(name):
    path = ROOT / ".tools" / name
    if (
        path.is_file()
        and hashlib.sha256(path.read_bytes()).hexdigest() == FIXTURES[name]
    ):
        return path.read_bytes()
    return None


def migration(folder):
    engine = create_engine("sqlite:///" + str(folder / "geneark.sqlite3"))
    cfg = Config(str(ROOT / "alembic.ini"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.check(cfg)
        assert not conn.exec_driver_sql("PRAGMA foreign_key_check").all()
        assert conn.exec_driver_sql("PRAGMA integrity_check").scalar() == "ok"
        version = conn.exec_driver_sql(
            "SELECT version_num FROM alembic_version"
        ).scalar()
    engine.dispose()
    return version


def inventory(c):
    packages = {}
    for pkg in [
        "biopython",
        "rasterio",
        "geopandas",
        "shapely",
        "numpy",
        "pandas",
        "pyproj",
        "fastapi",
        "sqlalchemy",
        "alembic",
        "msprime",
        "tskit",
    ]:
        try:
            packages[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            packages[pkg] = "missing"
    versions = c.get("/api/comparisons/tools").json()
    pop = c.get("/api/population/tools").json()
    eco = c.get("/api/ecology/tools").json()
    packages.update(
        {
            "MAFFT": versions["mafft"],
            "BLASTN": versions["blastn"],
            "BLASTP": versions["blastp"],
            "VEP": check_tools.executable("vep", "--help"),
            "SnpEff": versions["snpeff"] or versions["annotation_block"],
            "PLINK 2": pop["plink"],
            pop["engine"]: pop["version"],
            "SLiM": check_tools.executable("slim", "-v"),
            "Java": eco["java"],
            "MaxEnt JAR SHA-256": eco["jar_sha256"],
        }
    )
    return packages


def run(folder, online):
    times = []
    ids = []
    seed = secrets.randbits(32)

    def block(op, reason):
        times.append([op, "BLOCKED", reason, None])

    def timed(op, size, fn):
        start = time.perf_counter()
        try:
            result = fn()
            result.raise_for_status()
            if (
                result.headers.get("content-type", "").startswith("application/json")
                and result.json().get("status") == "failed"
            ):
                raise RuntimeError("Job failed")
        except Exception as exc:  # noqa: BLE001 - record a failed operation and continue independent measurements
            times.append([op, "FAILED", size + " · " + type(exc).__name__, None])
            return None
        times.append([op, "PASS", size, round((time.perf_counter() - start) * 1000, 2)])
        return result

    def project(name, species=""):
        id = (
            c.post("/api/projects", json={"name": name, "species": species})
            .raise_for_status()
            .json()["id"]
        )
        ids.append(id)
        return id

    def upload(p, name, data, source, origin):
        r = (
            c.post(
                "/api/projects/" + p + "/datasets",
                files={"file": (name, data)},
                data={"source": source, "origin": origin},
            )
            .raise_for_status()
            .json()
        )
        assert r["attributes"]["qc"]["status"] in ("valid", "warning")
        return r["id"]

    def measure_upload(p, name, raw, source, origin):
        start = time.perf_counter()
        id = upload(p, name, raw, source, origin)
        times.append(
            [
                "Upload + QC",
                "PASS",
                f"{name} · {len(raw)} bytes",
                round(1000 * (time.perf_counter() - start), 2),
            ]
        )
        return id

    with TestClient(create_app(folder)) as c:
        tools = inventory(c)
        p = project("DEMO / SYNTHETIC DATA · newly generated alignment")
        rng = random.Random(seed)
        seq = "".join(rng.choices("ACGT", k=750))
        other = seq[:220] + ("C" if seq[220] != "C" else "A") + seq[221:]
        pair = [
            measure_upload(
                p,
                name,
                f">synthetic_{i}\n{s}\n".encode(),
                f"DEMO / SYNTHETIC DATA · random seed {seed}",
                "synthetic",
            )
            for i, (name, s) in enumerate(
                [("demo-ref.fa", seq), ("demo-alt.fa", other)]
            )
        ]
        if tools["MAFFT"]:
            res = timed(
                "MAFFT",
                "2 × 750 nt synthetic",
                lambda: c.post(
                    "/api/comparisons",
                    json={
                        "project_id": p,
                        "reference": {"dataset_id": pair[0]},
                        "query": {"dataset_id": pair[1]},
                    },
                ),
            )
            if res is not None:
                data = res.json()
                assert (
                    data["statistics"]["variable_columns"] == 1
                    and data["differences"][0]["start"] == 221
                )
                evidence = (
                    c.get("/api/crispr/datasets/" + pair[0] + "/report")
                    .raise_for_status()
                    .json()
                )
                assert evidence["comparisons"][0]["id"] == data["id"] and all(
                    i["status"] == "unavailable" for i in evidence["evidence"]
                )
        else:
            block("MAFFT", "Missing executable")
        block("Azimuth scoring", "Provenance only. No operational scoring integration.")
        block("Cas-OFFinder scan", "Provenance only. No operational scan integration.")
        raw = fixture("arabidopsis-panel.vcf")
        if raw and tools["PLINK 2"]:
            p = project("Public plant panel", "Arabidopsis thaliana")
            d = measure_upload(
                p,
                "arabidopsis-panel.vcf",
                raw,
                VCF + " · 64 records per chromosome, upstream Beagle processing",
                "observed",
            )
            res = timed(
                "PLINK 2",
                f"{len(raw)} bytes · public VCF",
                lambda: c.post("/api/population/datasets/" + d + "/qc"),
            )
            if res is not None:
                q = res.json()
                names = q["results"]["eligible"]
                route = "/api/population/runs/" + q["id"]
                timed(
                    "Mendelian draw",
                    "2 parents",
                    lambda: c.post(
                        route + "/offspring", json={"parents": names[:2], "seed": 42}
                    ),
                )
                timed(
                    "12-founder simulation",
                    "50 generations × 5 paired replicates · 48 individuals · 2 donors",
                    lambda: c.post(
                        route + "/rescue",
                        json={
                            "founders": names[:12],
                            "donors": names[12:14],
                            "donor_fraction": 0.1,
                            "seed": 42,
                        },
                    ),
                )
            else:
                block("Breeding", "PLINK failed")
        else:
            for name in ("PLINK 2", "Breeding"):
                block(name, "Missing PLINK or verified public VCF fixture")
        if online and all(fixture(k) for k in FIXTURES if k.endswith(".tif")):
            species = "Capra ibex"
            p = project("Alpine habitat", species)
            snap = timed(
                "GBIF",
                "up to 300 records · live network",
                lambda: c.post(
                    "/api/projects/" + p + "/occurrences",
                    json={"species": species, "limit": 300},
                ),
            )
            layers = []
            for kind, n, unit, low, high in [
                ("temperature", "bio_1", "°C", -10, 10),
                ("precipitation", "bio_12", "mm", 500, 2500),
                ("elevation", "elev", "m", 1200, 4000),
            ]:
                name = f"alps-{n}.tif"
                d = measure_upload(
                    p,
                    name,
                    fixture(name),
                    CLIMATE
                    + "wc2.1_10m_"
                    + n.split("_")[0]
                    + ".zip · native crop 4–17°E, 43–49°N",
                    "unverified",
                )
                layers.append(
                    {
                        "kind": kind,
                        "dataset_id": d,
                        "minimum": low,
                        "maximum": high,
                        "weight": 1,
                        "unit": unit,
                        "origin": "hypothetical",
                    }
                )
            body = {
                "species": species,
                "occurrences": snap.json()["id"] if snap is not None else None,
                "layers": layers,
                "threshold": 0.5,
                "threshold_origin": "hypothetical",
            }
            r = timed(
                "Habitat + stress",
                "3 × 78 × 36 cells · +2.5°C",
                lambda: c.post("/api/ecology/" + p + "/runs", json=body),
            )
            if r is not None:
                result = r.json()
                times[-1][2] += " · " + result["engine"]
                if result["maxent"]["reason"]:
                    block("MaxEnt", result["maxent"]["reason"])
                else:
                    tools["MaxEnt"] = result["maxent"]["version"]
        else:
            block("Habitat + stress", "Requires --online and verified WorldClim crops")
    # Reopen the database before collecting results, including file integrity checks.
    with TestClient(create_app(folder)) as c:
        projects = []
        for id in ids:
            url = "/api/projects/" + id + "/report"
            s = c.get(url).raise_for_status().json()
            projects.append(s)
            response = timed(
                "Project Markdown",
                f"{len(s['datasets'])} inputs, {len(s['runs'])} jobs",
                lambda url=url: c.get(url + "?download=true"),
            )
            if response is not None:
                (folder / (id + ".md")).write_bytes(response.content)
            for job in s["runs"]:
                if job["status"] != "completed":
                    times.append([job["task"], "FAILED", job["status"], None])
                else:
                    assert (
                        hashlib.sha256(c.get(job["url"]).content).hexdigest()
                        == job["sha256"]
                    )
    return {
        "time": now(),
        "hardware": f"{platform.platform()} · {platform.processor()} · {os.cpu_count()} logical CPUs · Python {platform.python_version()} · Node {subprocess.check_output(['node', '-v'], text=True).strip()}",
        "tools": tools,
        "times": times,
        "projects": projects,
        "migration": migration(folder),
        "seed": seed,
    }
