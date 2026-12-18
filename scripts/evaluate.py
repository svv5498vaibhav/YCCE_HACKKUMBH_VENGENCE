"""Run checks and regenerate the repository evaluation from isolated benchmark evidence."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import UTC, datetime

from backend.config import ROOT

from .benchmark import run


def command(args, folder, label, online=False):
    env = {**os.environ, "GENEARK_ONLINE": "1" if online else "0", "PYTHONUTF8": "1"}
    proc = subprocess.run(
        args,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )
    (folder / (label + ".log")).write_text(proc.stdout + proc.stderr, encoding="utf8")
    print(label, proc.returncode, flush=True)
    return proc.returncode == 0, proc.stdout


def render(folder, data):
    root = ET.parse(folder / "tests.xml")
    cases = root.findall(".//testcase")
    failed = [
        c for c in cases if c.find("failure") is not None or c.find("error") is not None
    ]
    skipped = [c for c in cases if c.find("skipped") is not None]
    passed = [c for c in cases if c not in failed + skipped]
    tests = {c.get("name") for c in passed}

    def status(*names):
        return (
            "IMPLEMENTED AND TESTED"
            if all(n in tests for n in names)
            else "IMPLEMENTED NOT TESTED"
        )

    tools = data["tools"]
    runs = [
        r for p in data["projects"] for r in p["runs"] if r["status"] == "completed"
    ]
    executed = {r["task"] for r in runs}

    def operation(task):
        return "IMPLEMENTED AND TESTED" if task in executed else "BLOCKED"

    rows = [
        (
            "Projects, SQLite and file storage",
            status("test_restart", "test_validation"),
            "Local single-user runtime",
        ),
        (
            "Datasets, QC, archive and downloads",
            status("test_lifecycle", "test_geo"),
            "Structural checks and provenance",
        ),
        (
            "NCBI, ENA, Ensembl and GBIF lookup",
            status("test_public_records"),
            "Network-dependent",
        ),
        (
            "MAFFT and variant candidates",
            operation("pairwise_mafft"),
            "Selected forward regions only",
        ),
        (
            "BLAST+ similarity",
            "BLOCKED"
            if not tools["BLASTN"] and not tools["BLASTP"]
            else "IMPLEMENTED NOT TESTED",
            "No live search in this benchmark",
        ),
        ("Orthology", "NOT IMPLEMENTED", "No confirmed ortholog calls"),
        (
            "SnpEff annotation",
            "BLOCKED"
            if not tools["SnpEff"]
            or "unavailable" in str(tools["SnpEff"])
            or "missing" in str(tools["SnpEff"])
            else "IMPLEMENTED NOT TESTED",
            "Requires compatible database and verified mapping",
        ),
        ("VEP", "NOT IMPLEMENTED", "No VEP adapter"),
        (
            "CRISPR provenance",
            status("test_read_only_report"),
            "Read-only digest and prior comparisons",
        ),
        ("SpCas9 NGG discovery", "NOT IMPLEMENTED", "No guide outputs"),
        (
            "Doench 2016 / Azimuth and Cas-OFFinder",
            "BLOCKED",
            "No operational analysis endpoints or substitute models",
        ),
        ("PLINK 2 genotype QC", operation("plink_qc"), "Individual diploid calls"),
        ("Mendelian offspring", operation("offspring"), "Seeded transmissions"),
        (
            "12-founder rescue",
            operation("rescue"),
            "Custom independent-locus simulator",
        ),
        ("SLiM, msprime and tskit", "NOT IMPLEMENTED", "Inventory only"),
        (
            "GBIF presence and WorldClim import",
            status("test_import_and_analysis", "test_coordinates"),
            "Manual raster import and paged presence lookup",
        ),
        (
            "MaxEnt and +2.5°C",
            operation("habitat") if tools.get("MaxEnt") else "BLOCKED",
            "Same fitted model for stress projection",
        ),
        (
            "Range baseline and future layers",
            status("test_import_and_analysis"),
            "Fixture coverage only for future replacement layers",
        ),
        (
            "Conditional persistence",
            status("test_holdout_persistence"),
            "Synthetic test assumptions only",
        ),
        (
            "Project reports",
            status("test_reports"),
            "Saved jobs and artifact integrity",
        ),
        (
            "Dashboard, charts and maps",
            "IMPLEMENTED AND TESTED"
            if data["browser"] == "PASS"
            else "IMPLEMENTED NOT TESTED",
            "See browser check",
        ),
        (
            "Workspace access",
            "PARTIAL",
            "Optional shared key and origin checks. No user accounts or ownership roles",
        ),
        (
            "Jobs",
            "PARTIAL",
            "Inline execution with database status. No background queue or crash recovery",
        ),
        ("PostgreSQL", "IMPLEMENTED NOT TESTED", "SQLite used for this evaluation"),
        ("Redis and Celery", "NOT IMPLEMENTED", "No workers configured"),
    ]
    out = [
        "# GeneArk evaluation",
        "",
        f"Generated {data['time']} · {folder.relative_to(ROOT).as_posix()}",
        "",
        data["hardware"],
        "",
        "## Verification",
        "",
        f"- Backend suite · {len(passed)} passed, {len(failed)} failed or errored, {len(skipped)} skipped · process {data['tests']}",
        f"- TypeScript and Vite production build · {data['build']}",
        f"- Headless demo smoke test · {data['browser']} {data.get('browser_info', '')}",
        f"- SQLite · Alembic revision {data['migration']}, no pending schema operations, foreign keys and integrity checked. Results read back after restart.",
        "- Module classifications distinguish the local implementation from unverified external tools. A fixture pass tests code behavior only.",
    ]
    for c in failed + skipped:
        out.append(
            "- "
            + c.get("classname")
            + "."
            + c.get("name")
            + " · "
            + ("SKIPPED" if c in skipped else "FAILED")
        )

    def table(title, headers, values):
        out.extend(
            [
                "",
                "## " + title,
                "",
                " | ".join(headers),
                " | ".join(["---"] * len(headers)),
            ]
        )
        for row in values:
            out.append(
                " | ".join(
                    str(v).replace("|", "&#124;").replace("\n", " ") for v in row
                )
            )

    table("Module audit", ["Module", "Classification", "Scope"], rows)
    table(
        "Detected tools and run versions",
        ["Component", "Evidence"],
        [(k, v or "missing") for k, v in tools.items()],
    )
    table(
        "Measured requests",
        ["Operation", "Status", "Input or reason", "Elapsed ms"],
        [(a, b, c, d if d is not None else "—") for a, b, c, d in data["times"]],
    )
    out.extend(
        [
            "",
            "Each timing is one wall-clock observation through FastAPI TestClient including database and file operations. Upload includes structural QC. GBIF includes network time. Markdown includes result integrity checks. These are local measurements without load testing.",
            "",
            "## Persisted evidence",
            "",
            f"New FASTA seed {data['seed']}. Separate projects keep unrelated organisms and synthetic inputs apart. Per-record licences remain in the saved GBIF snapshot.",
        ]
    )
    for project in data["projects"]:
        out.extend(["", "### " + project["name"], "", project["id"], ""])
        for d in project["datasets"]:
            out.append(
                f"- {d['filename']} · {d['bytes']} bytes · {d['origin']} · QC {d['qc']} · {d['source']} · SHA-256 `{d['sha256']}`"
            )
            if d["retrieved"]:
                out.append(
                    f"  - Retrieved {d['retrieved']} · {d['accession']} · {d['license']}"
                )
        for r in project["runs"]:
            out.extend(
                [
                    "",
                    f"**{r['task']}** · {r['status']} · {r['tool']} {r['version']} · run `{r['id']}`",
                    "",
                ]
            )
            if r["synthetic"]:
                out.extend(["**DEMO / SYNTHETIC DATA**", ""])
            out.extend(
                [
                    ", ".join(f"{k} = {v}" for k, v in r["metrics"].items()),
                    "",
                    r["limit"],
                ]
            )
            if r.get("sha256"):
                out.extend(["", f"Report SHA-256 `{r['sha256']}`"])
            for w in r["warnings"]:
                out.append("- " + str(w))
    out.extend(
        [
            "",
            "## Interpretation",
            "",
            "The public Arabidopsis example is a fixed-stride subset with upstream Beagle processing and undeclared assembly. Founder and donor selections are illustrative. Simulations do not establish fitness, persistence or rescue benefit.",
            "",
            "The Alpine example uses 1970–2000 climate normals, an opportunistic GBIF sample and a hypothetical 0.5 threshold. Review eastern holdout capture before interpreting area changes. No future climate forecast, experimental validation or demographic inference is claimed.",
            "",
            "This is a local MVP. See README.md for rerun commands and DATA_READINESS.md for source preparation.",
        ]
    )
    (ROOT / "EVAL_REPORT.md").write_text("\n".join(out) + "\n", encoding="utf8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--online", action="store_true")
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    folder = (
        ROOT / "data" / "evaluations" / datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    )
    folder.mkdir(parents=True)
    print(folder, flush=True)
    passed, _ = command(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "--tb=short",
            "--junitxml=" + str(folder / "tests.xml"),
        ],
        folder,
        "tests",
        args.online,
    )
    built, _ = command(
        [shutil.which("npm.cmd") or "npm", "--prefix", "frontend", "run", "build"],
        folder,
        "build",
    )
    smoke = "NOT RUN"
    info = ""
    if args.browser:
        ok, stdout = command(["node", "frontend/smoke.mjs"], folder, "browser")
        smoke = "PASS" if ok else "FAILED"
        if ok:
            info = stdout.strip()
    data = run(folder, args.online)
    data.update(
        tests="PASS" if passed else "FAILED",
        build="PASS" if built else "FAILED",
        browser=smoke,
        browser_info=info,
    )
    (folder / "benchmark.json").write_text(json.dumps(data, indent=2), encoding="utf8")
    render(folder, data)
    print("Generated EVAL_REPORT.md")
    if (
        not passed
        or not built
        or smoke == "FAILED"
        or any(t[1] == "FAILED" for t in data["times"])
    ):
        sys.exit(1)


if __name__ == "__main__":
    main()
