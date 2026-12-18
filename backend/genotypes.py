"""Diploid, biallelic autosomal SNP panels and local PLINK 2 jobs."""

import csv
import gzip
import math
import os
import re
import shutil
import subprocess
from dataclasses import dataclass

import numpy as np

from .config import ROOT

SYNTHETIC = "Synthetic genotype data — not observed biological data."
FORMATS = {"vcf", "vcf.gz", "bcf"}
OPTIONS = [
    "--chr-set",
    "95",
    "no-x",
    "no-y",
    "no-xy",
    "no-mt",
    "--vcf-half-call",
    "missing",
    "--threads",
    "1",
]


def check(ok, message):
    if not ok:
        raise ValueError(message)


def binary():
    configured = os.getenv("PLINK2_BIN")
    local = ROOT / (configured or "tools/plink2/plink2.exe")
    if configured or (os.name == "nt" and local.is_file()):
        return str(local) if local.is_file() else None
    return shutil.which("plink2")


def version():
    path = binary()
    if not path:
        return None
    try:
        result = subprocess.run(
            [path, "--version"], capture_output=True, timeout=10, text=True, check=False
        )
        if result.returncode == 0 and result.stdout.startswith("PLINK v2."):
            return result.stdout.splitlines()[0]
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


def execute(directory, args, commands):
    path = binary()
    check(path, "PLINK 2 unavailable. Set PLINK2_BIN and restart the API.")
    entry = {"argv": [path, *args], "exit_code": None}
    commands.append(entry)
    try:
        result = subprocess.run(
            entry["argv"],
            cwd=directory,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=120,
            check=False,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError("PLINK 2 failed to start or exceeded 120 seconds.") from exc
    entry.update(exit_code=result.returncode, stderr=result.stderr[-1500:])
    check(
        result.returncode == 0,
        "PLINK 2 rejected the panel. " + (result.stderr or result.stdout)[-450:],
    )


def inspect_bcf(path):
    """Check GT widths before PLINK can normalize haploid calls to diploid.

    BCF 2.2 has a shared block followed by per-sample FORMAT vectors. Only
    GT-first records with two integer alleles per sample are in scope.
    """
    with gzip.open(path, "rb") as stream:

        def read(size):
            check(0 < size <= 64 * 1024 * 1024, "Unsupported BCF block size.")
            raw = stream.read(size)
            check(len(raw) == size, "Truncated BCF data.")
            return raw

        check(read(5) == b"BCF\x02\x02", "Expected compressed BCF 2.2.")
        header = read(int.from_bytes(read(4), "little")).decode("utf8")
        names = {"PASS": 0}
        for line in header.splitlines():
            match = re.match(r"##(?:FORMAT|FILTER|INFO)=<ID=([^,>]+)", line)
            if match:
                idx = re.search(r",IDX=(\d+)", line)
                names.setdefault(match[1], int(idx[1]) if idx else len(names))
        check("GT" in names, "BCF lacks the GT header.")
        while first := stream.read(4):
            shared = int.from_bytes(first, "little")
            individual = int.from_bytes(read(4), "little")
            check(shared >= 24, "Invalid BCF shared block.")
            fields = read(shared)
            samples = int.from_bytes(fields[20:23], "little")
            data = read(individual)
            sizes = {1: 1, 2: 2, 3: 4}
            width = sizes.get(data[0] & 15)
            check(
                width
                and data[0] >> 4 == 1
                and len(data) > width + 1
                and int.from_bytes(data[1 : 1 + width], "little") == names["GT"],
                "BCF must supply GT first.",
            )
            desc = data[1 + width]
            unit = sizes.get(desc & 15)
            check(
                unit
                and desc >> 4 == 2
                and samples
                and len(data) >= width + 2 + 2 * unit * samples,
                "BCF requires diploid genotype calls.",
            )
            alleles = np.frombuffer(
                data, dtype=f"<i{unit}", count=2 * samples, offset=width + 2
            )
            check(
                np.all((alleles >= 0) & (alleles < 6)),
                "Mixed ploidy or non-biallelic BCF genotype.",
            )
    return header


def to_vcf(source, fmt, directory, commands):
    target = directory / ("input." + fmt)
    shutil.copyfile(source, target)
    if fmt != "bcf":
        return target
    header = inspect_bcf(target)
    execute(
        directory,
        ["--bcf", target.name, *OPTIONS, "--export", "vcf", "--out", "decoded"],
        commands,
    )
    decoded = directory / "decoded.vcf"
    # Keep declarations PLINK may drop when re-exporting.
    with (
        (directory / "checked.vcf").open("wb") as output,
        decoded.open("rb") as original,
    ):
        output.write(original.readline())
        for line in header.splitlines():
            if line.startswith("##reference=") or (
                line.startswith("##source=") and SYNTHETIC in line
            ):
                output.write((line + "\n").encode())
        shutil.copyfileobj(original, output)
    return directory / "checked.vcf"


def synthetic(seed):
    rng = np.random.default_rng(seed)
    lines = [
        "##fileformat=VCFv4.2",
        "##source=" + SYNTHETIC,
        "##reference=GeneArk-Demo-1",
        "##contig=<ID=1,length=1000000>",
        '##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">',
        "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\t"
        + "\t".join(f"DEMO{i:02}" for i in range(1, 25)),
    ]
    for i in range(96):
        p = rng.uniform(0.05, 0.95)
        genotypes = rng.binomial(2, p, 24)
        lines.append(
            f"1\t{1000 * (i + 1)}\tdemo{i + 1}\tA\tG\t.\tPASS\t.\tGT\t"
            + "\t".join(("0/0", "0/1", "1/1")[v] for v in genotypes)
        )
    return ("\n".join(lines) + "\n").encode()


@dataclass
class Panel:
    samples: list[str]
    loci: list[str]
    calls: np.ndarray  # sample by locus, alternate copy counts 0/1/2, missing = -1
    reference: str
    warnings: list[str]


def parse(path, assembly=""):
    samples = []
    markers = []
    seen = set()
    refs = set()
    rows = []
    warnings = []
    lengths = {}
    partial = 0
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig") as stream:
        for n, line in enumerate(stream, 1):
            if line.startswith("##reference="):
                refs.add(line.strip().split("=", 1)[1])
            if line.startswith("##contig="):
                match = re.search(r"ID=([^,>]+),length=(\d+)", line, re.IGNORECASE)
                if match:
                    lengths[match[1]] = int(match[2])
            if line.startswith("##"):
                continue
            fields = line.rstrip("\r\n").split("\t")
            if line.startswith("#CHROM"):
                samples = fields[9:]
                check(
                    samples
                    and len(samples) == len(set(samples))
                    and all(
                        re.fullmatch(r"[A-Za-z0-9_.:-]+", s) and s not in {"0", "."}
                        for s in samples
                    ),
                    "Expected unique nonempty individual sample IDs without whitespace or missing ID markers.",
                )
                continue
            check(
                samples and len(fields) == 9 + len(samples),
                f"Invalid sample count at row {n}.",
            )
            chrom, pos, _, ref, alt = fields[:5]
            check(
                re.fullmatch(r"(?:chr)?[1-9]\d?", chrom, re.IGNORECASE)
                and int(chrom.lower().removeprefix("chr")) <= 95,
                f"Row {n} requires a numeric autosome 1–95 (optional chr prefix).",
            )
            check(
                pos.isdecimal() and 0 < int(pos) <= lengths.get(chrom, 2147483646),
                f"Invalid position at row {n}.",
            )
            key = f"{int(chrom.lower().removeprefix('chr'))}:{int(pos)}"
            check(
                key not in seen,
                f"Duplicate genomic position {key}. Supply one variant per position.",
            )
            seen.add(key)
            check(
                ref != alt and all(re.fullmatch("[ACGT]", a) for a in (ref, alt)),
                f"Only biallelic A/C/G/T SNPs are supported. Check {key}.",
            )
            check(fields[8].split(":")[0] == "GT", f"Missing GT at {key}.")
            row = []
            for value in fields[9:]:
                gt = value.partition(":")[0]
                if gt == ".":
                    row.append(255)
                    continue
                check(
                    re.fullmatch(r"[01.][/|][01.]", gt),
                    f"Expected diploid biallelic GT at {key}.",
                )
                if "." in gt:
                    partial += gt.count(".") == 1
                    row.append(255)
                else:
                    row.append(gt.count("1"))
            rows.append(bytes(row))
            markers.append(f"{key}:{ref}:{alt}")
            check(
                len(rows) * len(samples) <= 25_000_000,
                "Local panel exceeds 25 million calls. Use a smaller panel.",
            )
    check(len(refs) <= 1, "Multiple conflicting reference declarations.")
    reference = next(iter(refs), "")
    if assembly and reference and not any(ch in reference for ch in ("/", "\\")):
        check(
            assembly.casefold() == reference.casefold(),
            "Dataset assembly conflicts with VCF reference declaration.",
        )
    if not assembly and not reference:
        warnings.append("Reference assembly unknown. Within-panel comparisons only.")
    elif reference and any(ch in reference for ch in ("/", "\\")):
        warnings.append(
            "The VCF declares a reference path. Its identity has not been matched to an assembly."
        )
    warnings.append(
        "Assumes diploid autosomes. Assembly and REF bases have not been independently verified."
    )
    if partial:
        warnings.append(f"{partial} partially missing genotypes treated as missing.")
    check(rows, "No genotype rows.")
    matrix = (
        np.frombuffer(b"".join(rows), dtype=np.int8).reshape(len(rows), len(samples)).T
    )
    check(np.any(matrix >= 0), "No called diploid genotypes.")
    return Panel(samples, markers, matrix, reference, warnings)


def read_table(path):
    with path.open(encoding="utf8") as f:
        yield from csv.DictReader(f, delimiter="\t")


def number(value):
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except ValueError:
        return None


def metrics(directory, fmt, panel, commands):
    base = [
        "--bcf" if fmt == "bcf" else "--vcf",
        "input." + fmt,
        *OPTIONS,
        "--set-all-var-ids",
        "@:#",
    ]
    execute(directory, [*base, "--missing", "--freq", "--out", "qc"], commands)
    files = ["qc.smiss", "qc.vmiss", "qc.afreq"]
    samples = [
        {
            "id": r.get("#IID", r.get("IID")),
            "missing": int(r["MISSING_CT"]),
            "missing_rate": number(r["F_MISS"]),
        }
        for r in read_table(directory / "qc.smiss")
    ]
    check(
        [s["id"] for s in samples] == panel.samples,
        "PLINK sample IDs or order differ from the input.",
    )
    eligible = []
    for i, s in enumerate(samples):
        check(
            s["missing"] == int((panel.calls[i] < 0).sum()),
            "PLINK missingness disagrees with diploid calls.",
        )
        if s["missing"] < len(panel.loci):
            eligible.append(s["id"])
    variant_preview = []
    polymorphic = common = total = 0
    for freq, missing in zip(
        read_table(directory / "qc.afreq"),
        read_table(directory / "qc.vmiss"),
        strict=True,
    ):
        p = number(freq["ALT_FREQS"])
        rate = number(missing["F_MISS"])
        total += 1
        polymorphic += p is not None and 0 < p < 1
        common += (
            p is not None and 0.05 <= p <= 0.95 and rate is not None and rate <= 0.1
        )
        if total <= 100:
            variant_preview.append(
                {
                    "id": freq["ID"],
                    "ref": freq["REF"],
                    "alt": freq["ALT"],
                    "alt_frequency": p,
                    "missing_rate": rate,
                }
            )
    check(total == len(panel.loci), "PLINK returned an unexpected variant count.")
    if polymorphic:
        execute(
            directory,
            [
                *base,
                "--het",
                "small-sample",
                "cols=het,hom,nobs,f",
                "--out",
                "diversity",
            ],
            commands,
        )
        files.append("diversity.het")
        for sample, r in zip(
            samples, read_table(directory / "diversity.het"), strict=True
        ):
            sample.update(
                heterozygous=number(r["O(HET)"]),
                homozygous=number(r["O(HOM)"]),
                f=number(r["F"]),
            )
        panel.warnings.append(
            "F uses within-panel frequencies with small-sample correction. Linked loci, relatedness and structure affect this estimate."
        )
    else:
        panel.warnings.append(
            "No polymorphic loci. F and PLINK heterozygosity estimates unavailable."
        )
    pca = []
    if len(eligible) == len(samples) and 4 <= len(samples) <= 2000 and common >= 3:
        try:
            execute(
                directory,
                [
                    *base,
                    "--read-freq",
                    "qc.afreq",
                    "--maf",
                    "0.05",
                    "--geno",
                    "0.1",
                    "--pca",
                    "2",
                    "--out",
                    "structure",
                ],
                commands,
            )
            files += ["structure.eigenvec", "structure.eigenval"]
            pca = [
                {
                    "id": r.get("#IID", r.get("IID")),
                    "pc1": number(r["PC1"]),
                    "pc2": number(r["PC2"]),
                }
                for r in read_table(directory / "structure.eigenvec")
            ]
            panel.warnings.append(
                "Exploratory PCA only. MAF ≥ 0.05, missingness ≤ 10%. No LD pruning or relatedness correction."
            )
        except ValueError as exc:
            panel.warnings.append("PCA unavailable. " + str(exc))
    else:
        panel.warnings.append(
            "PCA skipped. This demo requires 4–2,000 called samples, none entirely missing, and three common low-missingness markers."
        )
    return {
        "samples": samples,
        "eligible": eligible,
        "variants": total,
        "preview": variant_preview,
        "polymorphic": polymorphic,
        "pca": pca,
        "files": files,
        "warnings": panel.warnings,
        "reference": panel.reference,
    }
