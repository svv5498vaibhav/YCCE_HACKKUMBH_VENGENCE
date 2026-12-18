"""GBIF presence snapshots. Preserve every source record alongside coordinate QC."""

import io
import json
import math
from collections import Counter

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from . import qc, sources


class Search(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    species: str = Field(min_length=3, max_length=150)
    limit: int = Field(default=200, ge=1, le=1000)


def classify(rows):
    seen = set()
    points = []
    for r in rows:
        x, y = r.get("decimalLongitude"), r.get("decimalLatitude")
        u = r.get("coordinateUncertaintyInMeters")
        p = {
            k: r.get(k)
            for k in (
                "key",
                "gbifID",
                "occurrenceID",
                "datasetKey",
                "datasetDOI",
                "doi",
                "license",
                "eventDate",
                "year",
                "month",
                "day",
                "scientificName",
                "issues",
                "coordinateUncertaintyInMeters",
            )
        }
        reasons = []
        status = "VALID"
        if (
            not all(isinstance(v, (float, int)) and math.isfinite(v) for v in (x, y))
            or abs(x) > 180
            or abs(y) > 90
        ):
            status = "INVALID"
            reasons.append("Missing or out-of-range coordinates")
            x = y = None
        else:
            if (x, y) in seen:
                reasons.append("Duplicate coordinate")
            flags = set(r.get("issues") or [])
            if (
                x == 0
                or y == 0
                or abs(y) == 90
                or r.get("hasGeospatialIssue")
                or flags.intersection(
                    {
                        "COUNTRY_COORDINATE_MISMATCH",
                        "ZERO_COORDINATE",
                        "COORDINATE_INVALID",
                        "COORDINATE_REPROJECTED_SUSPICIOUS",
                        "COORDINATE_OUT_OF_RANGE",
                    }
                )
            ):
                reasons.append("Check location or GBIF flags")
            if u is not None and (u <= 0 or u > 10000):
                reasons.append("Uncertainty outside (0, 10000] m")
            if reasons:
                status = "NEEDS_REVIEW"
            else:
                seen.add((x, y))
                if "COORDINATE_ROUNDED" in flags:
                    status = "WARNING"
                    reasons.append("Rounded coordinates")
                if u is None:
                    status = "WARNING"
                    reasons.append("Unreported coordinate uncertainty")
        points.append(dict(p, x=x, y=y, status=status, reasons=reasons))
    return points


def acquire(spec):
    match = sources.fetch(
        "https://api.gbif.org/v2/species/match", {"scientificName": spec.species}
    )
    usage = match.get("usage", {})
    if (
        match.get("diagnostics", {}).get("matchType") != "EXACT"
        or usage.get("rank") != "SPECIES"
        or usage.get("status") != "ACCEPTED"
        or not usage.get("key")
    ):
        raise HTTPException(422, "Supply an exact accepted GBIF species name.")
    rows = []
    params = {
        "taxonKey": usage["key"],
        "hasCoordinate": "true",
        "occurrenceStatus": "PRESENT",
    }
    while len(rows) < spec.limit:
        page = sources.fetch(
            sources.GBIF + "search",
            dict(params, offset=len(rows), limit=min(100, spec.limit - len(rows))),
        )
        batch = page.get("results")
        if not isinstance(batch, list):
            raise HTTPException(502, "Malformed GBIF occurrence page.")
        rows.extend(batch)
        if not batch or page.get("endOfRecords"):
            break
    if not rows:
        raise HTTPException(422, "No georeferenced presences returned.")
    points = classify(rows)
    attrs = {
        "provider": "gbif",
        "kind": "presence_snapshot",
        "species": spec.species,
        "query": spec.species,
        "accession": str(usage["key"]),
        "retrieved_at": qc.now(),
        "limit": spec.limit,
        "counts": dict(Counter(p["status"] for p in points)),
        "licence": "See per-record license",
        "origin": "observed",
    }
    return io.BytesIO(
        json.dumps(
            {
                "metadata": attrs,
                "match": match,
                "params": params,
                "records": rows,
                "points": points,
            },
            allow_nan=False,
        ).encode()
    ), attrs
