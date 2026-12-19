"""Structural QC only. Source files are opened read-only."""

import csv
import gzip
import io
import json
import math
import re
import zlib
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from Bio import SeqIO
from Bio.SeqIO.QualityIO import FastqGeneralIterator

from . import genotypes

FORMATS = {
    "fa": "fasta",
    "fna": "fasta",
    "fasta": "fasta",
    "fq": "fastq",
    "fastq": "fastq",
    "vcf": "vcf",
    "gff3": "gff3",
    "gtf": "gtf",
    "bed": "bed",
    "csv": "csv",
    "tsv": "tsv",
    "json": "json",
    "geojson": "geojson",
    "gpkg": "gpkg",
    "tif": "geotiff",
    "tiff": "geotiff",
    "zip": "shapefile",
}


def now():
    return datetime.now(UTC).isoformat()


def identify(name):
    lower = name.lower()
    if lower.endswith(".vcf.gz"):
        return "vcf.gz"
    suffix = Path(lower).suffix[1:]
    if suffix == "bcf":
        if not genotypes.version():
            raise ValueError("BCF requires PLINK 2. Use VCF or VCF.GZ if unavailable.")
        return "bcf"
    if suffix in {"shp", "shx", "dbf"}:
        raise ValueError("Upload a ZIP with matching .shp, .shx and .dbf files.")
    if suffix not in FORMATS:
        raise ValueError(
            "Unsupported format. Use FASTA, FASTQ, VCF(.gz), GFF3, GTF, BED, CSV, TSV, JSON, GeoJSON, GeoPackage, zipped Shapefile or GeoTIFF."
        )
    return FORMATS[suffix]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sequences(stream, fmt, molecule, summary, warnings, errors):
    fastq = fmt == "fastq"
    ids = set()
    symbols = Counter()
    count = duplicates = empty = 0
    shortest, longest = None, 0
    if fastq:
        records = FastqGeneralIterator(stream)
        molecule = "DNA"
    else:
        require(stream.read(1) == ">", "FASTA must start with a > header.")
        stream.seek(0)
        records = (
            (rec.description, str(rec.seq), "") for rec in SeqIO.parse(stream, "fasta")
        )
    for title, seq, quality in records:
        count += 1
        name = title.split(maxsplit=1)[0] if title.strip() else ""
        if not name and len(errors) < 10:
            errors.append(f"Record {count} has no identifier.")
        if name in ids:
            duplicates += 1
        ids.add(name)
        if not seq:
            empty += 1
        if fastq:
            require(
                all(33 <= ord(c) <= 126 for c in quality),
                f"Invalid quality in read {count}.",
            )
        symbols.update(seq.upper())
        shortest = len(seq) if shortest is None else min(shortest, len(seq))
        longest = max(longest, len(seq))
    require(count, "No sequence records.")
    if duplicates:
        (warnings if fastq else errors).append(f"{duplicates} duplicate record IDs.")
    if empty:
        errors.append(f"{empty} empty sequences.")
    if molecule == "auto":
        molecule = "RNA" if "U" in symbols and "T" not in symbols else "DNA"
        warnings.append(
            f"Assumed {molecule} alphabet. Confirm the molecule type before use."
        )
    canonical = {"DNA": "ACGT", "RNA": "ACGU", "protein": "ACDEFGHIKLMNPQRSTVWY*"}[
        molecule
    ]
    ambiguous = "BXZJ" if molecule == "protein" else "RYSWKMBDHVN"
    invalid = sorted(set(symbols) - set(canonical + ambiguous))
    if invalid:
        errors.append(f"Invalid symbols for {molecule}: {', '.join(invalid[:20])}.")
    total = sum(symbols.values())
    uncertain = sum(symbols[x] for x in ambiguous)
    if uncertain:
        warnings.append(f"{uncertain} ambiguous symbols retained unchanged.")
    summary.update(
        records=count,
        molecule=molecule,
        total_length=total,
        shortest=shortest,
        longest=longest,
        ambiguous=uncertain,
        duplicates=duplicates,
        ambiguity_percent=round(100 * uncertain / max(1, total), 4),
        alphabet="".join(sorted(symbols))[:80],
    )
    return "Read review" if fastq else "Sequence review only. No individual genotypes."


def variants(stream, summary, warnings):
    require(
        re.fullmatch(r"##fileformat=VCFv4\.[0-5]", stream.readline().strip()),
        "Expected a VCF v4.x fileformat declaration.",
    )
    columns = None
    rows = called = missing = no_gt = 0
    samples = []
    for n, line in enumerate(stream, 2):
        if line.startswith("##") and columns is None:
            if (
                genotypes.SYNTHETIC in line
                or line.strip() == "##reference=GeneArk-Demo-1"
            ):
                summary["synthetic"] = True
            continue
        values = line.rstrip("\r\n").split("\t")
        prefix = f"VCF line {n} — "
        if columns is None:
            require(
                values[:8]
                == ["#CHROM", "POS", "ID", "REF", "ALT", "QUAL", "FILTER", "INFO"],
                prefix + "invalid header or delimiters.",
            )
            require(
                len(values) == 8 or (len(values) >= 10 and values[8] == "FORMAT"),
                prefix + "expected FORMAT and sample names.",
            )
            samples = values[9:]
            require(
                all(s.strip() for s in samples) and len(samples) == len(set(samples)),
                prefix + "missing or duplicate sample name.",
            )
            columns = len(values)
            continue
        require(
            len(values) == columns and all(values), prefix + "missing or extra columns."
        )
        chrom, pos, _, ref, alt, qual = values[:6]
        require(
            not chrom.startswith("#")
            and not re.search(r"\s", chrom)
            and pos.isdecimal()
            and int(pos) > 0,
            prefix + "invalid chromosome or position.",
        )
        require(re.fullmatch("[ACGTNacgtn]+", ref), prefix + "invalid REF.")
        alleles = [] if alt == "." else alt.split(",")
        require(
            all(
                re.fullmatch(
                    r"[ACGTNacgtn]+|\*|<[^<>\s]+>|[ACGTNacgtn.]*[\[\]][^:\s]+:\d+[\[\]][ACGTNacgtn.]*",
                    a,
                )
                for a in alleles
            ),
            prefix + "invalid or unsupported ALT.",
        )
        if qual != ".":
            require(
                math.isfinite(float(qual)) and float(qual) >= 0,
                prefix + "invalid QUAL.",
            )
        rows += 1
        if not samples:
            continue
        keys = values[8].split(":")
        require(
            all(keys)
            and len(set(keys)) == len(keys)
            and ("GT" not in keys or keys[0] == "GT"),
            prefix + "invalid FORMAT or misplaced GT.",
        )
        if "GT" not in keys:
            no_gt += 1
        for sample in values[9:]:
            fields = sample.split(":")
            require(
                all(fields) and len(fields) <= len(keys),
                prefix + "invalid sample fields.",
            )
            if keys[0] != "GT":
                continue
            gt = re.split(r"[/|]", fields[0])
            require(
                all(a == "." or (a.isdecimal() and int(a) <= len(alleles)) for a in gt),
                prefix + "invalid GT allele index.",
            )
            if "." in gt:
                missing += 1
            else:
                called += 1
    require(columns, "Missing #CHROM header.")
    summary.update(
        variants=rows,
        samples=len(samples),
        complete_calls=called,
        missing_calls=missing,
        rows_without_GT=no_gt,
    )
    if not called:
        warnings.append(
            "No complete sample genotypes. Unavailable for genotype analysis."
        )
    if missing or no_gt:
        warnings.append("Incomplete calls or missing GT fields require review.")
    return "Genotype review" if called else "Variant sites only"


def table(stream, fmt, summary):
    reader = csv.reader(stream, delimiter="," if fmt == "csv" else "\t", strict=True)
    header = next(reader, [])
    names = [x.strip() for x in header]
    require(
        len(names) >= 2 and all(names) and len(set(names)) == len(names),
        "Expected two or more unique, nonempty column names.",
    )
    count = 0
    for row in reader:
        require(
            len(row) == len(names),
            f"Row {reader.line_num} has {len(row)} columns, expected {len(names)}.",
        )
        count += 1
    require(count, "No data rows.")
    summary.update(rows=count, columns=len(names))
    return "Tabular review"


def annotations(stream, fmt, summary):
    count = 0
    bed = fmt == "bed"
    for i, line in enumerate(stream, 1):
        if line.startswith("##FASTA") and fmt == "gff3":
            break
        if (
            line.startswith("#")
            or not line.strip()
            or (bed and line.startswith(("track ", "browser ")))
        ):
            continue
        fields = line.rstrip("\r\n").split("\t")
        msg = f"Invalid {fmt.upper()} fields or coordinates at line {i}."
        require(
            fields[0] and (3 <= len(fields) <= 12 if bed else len(fields) == 9), msg
        )
        start, end = fields[1:3] if bed else fields[3:5]
        require(start.isdecimal() and end.isdecimal(), msg)
        require(0 <= int(start) < int(end) if bed else 1 <= int(start) <= int(end), msg)
        if not bed:
            require(
                fields[6] in {"+", "-", ".", "?"}
                and fields[7] in {"0", "1", "2", "."}
                and fields[8],
                msg,
            )
        count += 1
    require(count, "No annotation records.")
    summary.update(records=count)
    return "Interval review"


def structured(stream, fmt, summary):
    def invalid(token):
        raise ValueError("Non-finite JSON number.")

    obj = json.load(stream, parse_constant=invalid)
    require(
        isinstance(obj, (dict, list)) and obj,
        "Expected a nonempty JSON object or array.",
    )
    if fmt == "json":
        summary.update(container=type(obj).__name__, entries=len(obj))
        return "Metadata review"
    from shapely.geometry import shape

    require(isinstance(obj, dict), "Expected a GeoJSON object.")
    features = obj.get("features") if obj.get("type") == "FeatureCollection" else [obj]
    require(
        isinstance(features, list) and features, "Expected nonempty GeoJSON features."
    )
    for feature in features:
        require(isinstance(feature, dict), "Invalid GeoJSON feature.")
        if obj.get("type") == "FeatureCollection":
            require(
                feature.get("type") == "Feature", "Invalid FeatureCollection member."
            )
        geom = feature.get("geometry") if feature.get("type") == "Feature" else feature
        require(isinstance(geom, dict), "Missing geometry.")
        g = shape(geom)
        require(g.is_valid and not g.is_empty, "Empty or invalid geometry.")
        x, y, xmax, ymax = g.bounds
        require(
            -180 <= x <= xmax <= 180 and -90 <= y <= ymax <= 90,
            "Coordinates outside longitude and latitude bounds.",
        )
    summary.update(features=len(features))
    return "Spatial review"


def spatial(path, fmt, summary, warnings):
    if fmt == "geotiff":
        import rasterio

        with rasterio.open(path, driver="GTiff") as src:
            require(src.count > 0, "Raster has no bands.")
            src.read(1, window=((0, 1), (0, 1)))
            summary.update(
                width=src.width,
                height=src.height,
                bands=src.count,
                extent=", ".join(map(str, src.bounds)),
                resolution=" × ".join(map(str, src.res)),
                nodata=str(src.nodata),
                units=", ".join(u or "undeclared" for u in src.units),
                crs=str(src.crs or ""),
            )
            if not src.crs:
                warnings.append("Missing coordinate reference system.")
            if not src.crs or src.transform.is_identity:
                return "Georeferencing required"
        return "Raster review"
    import pyogrio

    uri = str(path)
    if fmt == "shapefile":
        with ZipFile(path) as archive:
            files = [p for p in archive.infolist() if not p.is_dir()]
            names = {p.filename.lower() for p in files}
            layers = [n for n in names if n.endswith(".shp")]
            require(
                len(layers) == 1 and len(files) == len(names),
                "Use one Shapefile per ZIP.",
            )
            stem = layers[0][:-4]
            require(
                all(stem + ext in names for ext in (".shx", ".dbf")),
                "Missing matching .shx or .dbf.",
            )
            require(
                all(
                    not re.search(r"(^/|\\|:|\.\.)", p.filename)
                    and p.file_size <= 1_000_000_000
                    for p in files
                ),
                "Unsafe ZIP member.",
            )
        uri = (
            "/vsizip/{"
            + path.as_posix()
            + "}/"
            + next(p.filename for p in files if p.filename.lower() == layers[0])
        )
    else:
        with path.open("rb") as f:
            require(f.read(16) == b"SQLite format 3\x00", "Expected a GeoPackage.")
    info = pyogrio.read_info(uri)
    require(
        info["driver"] == ("GPKG" if fmt == "gpkg" else "ESRI Shapefile"),
        "Wrong vector driver.",
    )
    require(info["features"] > 0 and info["geometry_type"], "No vector features.")
    summary.update(
        features=int(info["features"]),
        geometry=info["geometry_type"],
        crs=info["crs"] or "",
    )
    if not info["crs"]:
        warnings.append("Missing coordinate reference system.")
    if fmt == "gpkg":
        warnings.append("Only the first layer was inspected.")
    return "Spatial review" if info["crs"] else "Georeferencing required"


def stored_qc(attributes):
    """Read optional QC metadata without modifying legacy dataset records."""
    report = (attributes or {}).get("qc")
    report = report if isinstance(report, dict) else {}
    summary = report.get("summary")
    return {**report, "summary": summary if isinstance(summary, dict) else {}}


def validate(path, fmt, molecule="auto"):
    summary, warnings, errors = {}, [], []
    readiness = "Blocked"
    try:
        if fmt == "bcf":
            with TemporaryDirectory() as work:
                converted = genotypes.to_vcf(path, fmt, Path(work), [])
                with converted.open(encoding="utf8") as stream:
                    readiness = variants(stream, summary, warnings)
                warnings.append(
                    "BCF inspected via PLINK 2 VCF export. Partial calls count as missing."
                )
        elif fmt in {"geotiff", "shapefile", "gpkg"}:
            readiness = spatial(path, fmt, summary, warnings)
        else:
            opener = gzip.open if fmt == "vcf.gz" else open
            handle = (
                path
                if isinstance(path, io.StringIO)
                else opener(path, "rt", encoding="utf-8-sig", newline="")
            )
            with handle as stream:
                if fmt in {"fasta", "fastq"}:
                    readiness = sequences(
                        stream, fmt, molecule, summary, warnings, errors
                    )
                elif fmt in {"vcf", "vcf.gz"}:
                    readiness = variants(stream, summary, warnings)
                elif fmt in {"bed", "gtf", "gff3"}:
                    readiness = annotations(stream, fmt, summary)
                elif fmt in {"csv", "tsv"}:
                    readiness = table(stream, fmt, summary)
                elif fmt in {"json", "geojson"}:
                    readiness = structured(stream, fmt, summary)
                else:
                    errors.append("Unsupported format.")
    except ImportError:
        errors.append("Required parser unavailable. Check backend dependencies.")
    except (
        UnicodeError,
        OSError,
        EOFError,
        BadZipFile,
        zlib.error,
        RuntimeError,
        RecursionError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        OverflowError,
    ):
        errors.append(
            f"Cannot read {fmt} data. Check encoding, compression and structure."
        )
    except (ValueError, csv.Error) as exc:
        errors.append(str(exc)[:200])
    return {
        "status": "invalid" if errors else "warning" if warnings else "valid",
        "checked_at": now(),
        "summary": summary,
        "warnings": warnings,
        "errors": errors,
        "readiness": "Blocked" if errors else readiness,
    }
