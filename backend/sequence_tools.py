"""Local tools only. All FASTA and VCF data go into isolated, fixed-name files."""

import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

from Bio import SeqIO

from .config import ROOT

INSTALL = (
    "Windows: download https://mafft.cbrc.jp/alignment/software/mafft-7.526-win64-signed.zip "
    "and extract into tools so tools/mafft-win/mafft.bat exists. "
    "Or set MAFFT_BIN in .env to the full executable path. Restart the API. "
    "Debian/Ubuntu: sudo apt install mafft."
)
TIMEOUT = 90


def executable(name):
    configured = os.getenv(name.upper() + "_BIN")
    if configured:
        target = ROOT / configured
        return str(target) if target.is_file() else None
    if name == "mafft":
        bundled = ROOT / "tools/mafft-win/mafft.bat"
        if os.name == "nt" and bundled.is_file():
            return str(bundled)
    return shutil.which(name)


def invoke(args, directory=None, timeout=TIMEOUT):
    return subprocess.run(
        args,
        cwd=directory,
        capture_output=True,
        stdin=subprocess.DEVNULL,
        encoding="utf8",
        errors="replace",
        timeout=timeout,
        shell=False,
        check=False,
    )


def version(command):
    if not command or not command[0]:
        return None
    try:
        result = invoke(command, timeout=15)
        match = re.search(
            r"\b[vV]?(\d+\.\d+[.\w+-]*)", result.stdout + "\n" + result.stderr
        )
        if result.returncode == 0 and match:
            return match[1]
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


def snpeff():
    jar = ROOT / (os.getenv("SNPEFF_JAR") or "tools/snpEff.jar")
    if jar.is_file() and shutil.which("java"):
        return [shutil.which("java"), "-jar", str(jar)]
    binary = executable("snpEff")
    return [binary] if binary else []


def annotation_config():
    command = snpeff()
    database = os.getenv("SNPEFF_DB", "")
    data_dir = ROOT / os.getenv("SNPEFF_DATA", "tools/data")
    reference = ROOT / os.getenv("SNPEFF_REFERENCE", "")
    predictor = data_dir / database / "snpEffectPredictor.bin"
    if not command:
        return None, "SnpEff executable or Java/JAR unavailable."
    if (
        not re.fullmatch(r"[A-Za-z0-9_][\w.-]*", database)
        or not predictor.is_file()
        or not reference.is_file()
    ):
        return (
            None,
            "Configure SNPEFF_DB, SNPEFF_DATA and a matching single-contig SNPEFF_REFERENCE.",
        )
    release = version([*command, "-version"])
    if not release:
        return None, "SnpEff version check failed."
    return (command, database, data_dir, reference, predictor, release), None


def capabilities():
    mafft = version([executable("mafft"), "--version"])
    config, reason = annotation_config()
    return {
        "mafft": mafft,
        "install": INSTALL if not mafft else None,
        "blastn": version([executable("blastn"), "-version"]),
        "blastp": version([executable("blastp"), "-version"]),
        "snpeff": config[-1] if config else None,
        "database": config[1] if config else None,
        "annotation_block": reason,
    }


def blast(directory, seqs, protein):
    name = "blastp" if protein else "blastn"
    tool = executable(name)
    release = version([tool, "-version"])
    if not release:
        return {"status": "unavailable", "tool": name}
    for label, seq in zip(("reference", "query"), seqs, strict=True):
        (directory / (label + ".fa")).write_text(f">{label}\n{seq}\n", encoding="ascii")
    fields = "pident qcovhsp evalue bitscore qstart qend sstart send qseq sseq"
    args = [
        "-query",
        "query.fa",
        "-subject",
        "reference.fa",
        "-max_hsps",
        "1",
        "-outfmt",
        "6 " + fields,
    ]
    evidence = {"tool": name, "version": release, "parameters": args}
    try:
        proc = invoke([tool, *args], directory)
        if proc.returncode:
            return {**evidence, "status": "failed", "exit_code": proc.returncode}
        if not proc.stdout.strip():
            return {**evidence, "status": "no hit"}
        hit = dict(
            zip(fields.split(), proc.stdout.splitlines()[0].split("\t"), strict=True)
        )
        return {**evidence, "status": "possible homolog", "hit": hit}
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {**evidence, "status": "failed"}


def digest(path: Path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def assign_predictions(output, eligible):
    evidence = {}
    for line in output.splitlines():
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) < 8:
            raise ValueError("Malformed SnpEff output.")
        key = tuple(fields[i] for i in (0, 1, 3, 4))
        if key not in eligible:
            raise ValueError("Unmatched SnpEff output.")
        for prop in fields[7].split(";"):
            if not prop.startswith("ANN="):
                continue
            for ann in prop[4:].split(","):
                parts = ann.split("|")
                if (
                    len(parts) < 16
                    or parts[0] != fields[4]
                    or not parts[1]
                    or "ERROR" in parts[15]
                    or "WARNING" in parts[15]
                ):
                    continue
                evidence.setdefault(key, []).append(
                    {"terms": parts[1].split("&"), "impact": parts[2], "raw": ann}
                )
    for key, annotations in evidence.items():
        event = eligible[key]
        event["consequences"] = annotations
        event["verified_contig"] = key[0]
        event["verified_position"] = int(key[1])
    return len(evidence)


def annotate(directory, reference, assembly, events, record_start=1):
    config, reason = annotation_config()
    if not config:
        return {"status": "blocked", "reason": reason}
    command, database, data_dir, fasta, predictor, release = config
    info = {
        "tool": "SnpEff",
        "version": release,
        "database": database,
        "status": "blocked",
    }
    if assembly != database:
        return {
            **info,
            "reason": "Reference dataset assembly must equal the configured database ID.",
        }
    try:
        record = SeqIO.read(fasta, "fasta")
        contig = str(record.seq).upper()
        offset = contig.find(reference)
        if (
            offset < 0
            or contig.rfind(reference) != offset
            or not re.fullmatch(r"[\w.-]+", record.id)
        ):
            return {
                **info,
                "reason": "No unique forward match in the configured reference contig.",
            }
        eligible = {}
        for event in events:
            if event["kind"] == "SNP candidate" and event["evidence"] == "observed":
                position = (
                    offset + event["reference_record_position"] - record_start + 1
                )
                eligible[
                    (record.id, str(position), event["reference"], event["query"])
                ] = event
        if not eligible:
            return {**info, "reason": "No unambiguous SNP candidates to annotate."}
        lines = [
            "##fileformat=VCFv4.2",
            "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO",
        ]
        for chrom, pos, ref, alt in eligible:
            lines.append(f"{chrom}\t{pos}\t.\t{ref}\t{alt}\t.\tPASS\t.")
        (directory / "candidates.vcf").write_text(
            "\n".join(lines) + "\n", encoding="ascii"
        )
        info.update(
            reference_sha256=digest(fasta),
            database_sha256=digest(predictor),
            contig=record.id,
            offset=offset,
        )
        args = [
            "ann",
            "-noDownload",
            "-noStats",
            "-dataDir",
            str(data_dir),
            database,
            "candidates.vcf",
        ]
        proc = invoke([*command, *args], directory)
        if proc.returncode:
            return {
                **info,
                "reason": "SnpEff failed. Check configuration and database compatibility.",
                "exit_code": proc.returncode,
            }
        count = assign_predictions(proc.stdout, eligible)
        if not count:
            return {**info, "reason": "No matching warning-free ANN predictions."}
        return {**info, "status": "predicted", "annotated": count}
    except (ValueError, OSError, subprocess.TimeoutExpired):
        return {**info, "reason": "SnpEff or reference verification failed."}
