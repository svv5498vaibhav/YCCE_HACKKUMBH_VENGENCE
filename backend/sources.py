"""Small public record searches and bounded imports from fixed HTTPS endpoints."""

import json
import re
import threading
import time
from io import BytesIO
from typing import Literal

import requests
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .qc import now

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
ENSEMBL = "https://rest.ensembl.org/"
ENA = "https://www.ebi.ac.uk/ena/portal/api/search"
GBIF = "https://api.gbif.org/v1/occurrence/"
Provider = Literal["ncbi", "ensembl", "gbif", "ena"]
_lock = threading.Lock()
_last = 0.0


class Search(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    q: str = Field(min_length=1, max_length=160)
    kind: str = Field(default="", max_length=32)
    offset: int = Field(default=0, ge=0, le=9900)
    limit: int = Field(default=10, ge=1, le=50)


class Acquisition(Search):
    provider: Provider


def check(condition, message):
    if not condition:
        raise HTTPException(422, message)


def throttle():
    global _last
    with _lock:
        time.sleep(max(0, _last + 0.36 - time.monotonic()))
        _last = time.monotonic()


def fetch(url, params, fasta=False):
    for attempt in range(3):
        if url.startswith(EUTILS):
            throttle()
        try:
            with requests.get(
                url,
                params=params,
                timeout=(6, 20),
                stream=True,
                headers={
                    "User-Agent": "GeneArk/0.2",
                    "Accept": "text/x-fasta" if fasta else "application/json",
                },
                allow_redirects=False,
            ) as response:
                status = response.status_code
                if status == 200:
                    data = bytearray()
                    for block in response.iter_content(65536):
                        data.extend(block)
                        if len(data) > 32 * 1024 * 1024:
                            raise HTTPException(
                                413,
                                "Source response exceeds 32 MiB. Download from the provider and upload locally.",
                            )
                    if fasta:
                        if not data.startswith(b">"):
                            raise HTTPException(
                                502, "Provider returned no FASTA for that accession."
                            )
                        return bytes(data)
                    try:
                        value = json.loads(data)
                    except (ValueError, UnicodeError):
                        raise HTTPException(502, "Provider returned unreadable JSON.")
                    if isinstance(value, dict) and (
                        "error" in value or "ERROR" in value
                    ):
                        raise HTTPException(502, "Provider rejected this query.")
                    return value
                if status == 404:
                    raise HTTPException(404, "No matching provider record.")
                if status not in (408, 429, 500, 502, 503, 504):
                    raise HTTPException(
                        502,
                        f"Source returned HTTP {status}. Check the query and record identifier.",
                    )
                retry = response.headers.get("Retry-After", "")
                delay = min(int(retry), 10) if retry.isdigit() else 2**attempt
        except requests.RequestException:
            delay = 2**attempt
        if attempt < 2:
            time.sleep(delay)
    raise HTTPException(
        503,
        "Source unavailable after three attempts. Check connectivity or retry later.",
    )


def lookup(provider: Provider, search: Search):
    q, start, limit = search.q, search.offset, search.limit
    kind = (
        search.kind
        or {
            "ncbi": "nuccore",
            "ensembl": "species",
            "gbif": "occurrence",
            "ena": "read_run",
        }[provider]
    )
    rows, more = [], False
    base = {"ncbi": EUTILS, "ensembl": ENSEMBL, "ena": ENA, "gbif": GBIF}[provider]
    try:
        if provider == "ncbi":
            check(kind in {"nuccore", "assembly"}, "Choose nuccore or assembly.")
            params = {"db": kind, "retmode": "json", "tool": "GeneArk"}
            result = fetch(
                EUTILS + "esearch.fcgi",
                dict(params, term=q, retstart=start, retmax=limit),
            )["esearchresult"]
            ids = result["idlist"]
            more = start + len(ids) < min(int(result["count"]), 9900) and bool(ids)
            if ids:
                data = fetch(EUTILS + "esummary.fcgi", dict(params, id=",".join(ids)))[
                    "result"
                ]
                rows = [data[i] for i in ids]
        elif provider == "gbif":
            check(kind in {"occurrence", "record"}, "Choose occurrence or record.")
            if kind == "record":
                check(q.isdecimal(), "Supply a numeric GBIF record key.")
                rows = [fetch(GBIF + q, {})]
            else:
                data = fetch(
                    GBIF + "search",
                    {"scientificName": q, "offset": start, "limit": limit},
                )
                rows = data["results"]
                more = not data["endOfRecords"]
        elif provider == "ena":
            check(
                kind == "read_run" and re.fullmatch(r"\d+|[SED]RR\d+", q.upper()),
                "Use an ENA run accession or numeric taxon ID.",
            )
            query = f"tax_eq({q})" if q.isdecimal() else f'run_accession="{q.upper()}"'
            # Fetch a bounded prefix because the Portal API may ignore offsets.
            check(start + limit <= 500, "Limit ENA browsing to the first 500 records.")
            data = fetch(
                ENA,
                {
                    "result": "read_run",
                    "query": query,
                    "format": "json",
                    "fields": "run_accession,study_accession,scientific_name,instrument_platform,read_count",
                    "limit": start + limit + 1,
                },
            )
            rows = data[start : start + limit]
            more = len(data) > start + limit and start + 2 * limit <= 500
        else:
            check(
                kind in {"species", "gene", "sequence"},
                "Choose species, gene or sequence.",
            )
            if kind == "species":
                data = fetch(
                    ENSEMBL + "info/species", {"content-type": "application/json"}
                )["species"]
                hits = [r for r in data if q.lower() in json.dumps(r).lower()]
                rows, more = hits[start : start + limit], len(hits) > start + limit
            else:
                check(
                    re.fullmatch(r"[A-Za-z0-9_.-]+", q) and q not in {".", ".."},
                    "Use an Ensembl stable ID.",
                )
                route = "lookup/id/" if kind == "gene" else "sequence/id/"
                item = fetch(ENSEMBL + route + q, {"content-type": "application/json"})
                if kind == "sequence":
                    item["length"] = len(item.pop("seq"))
                rows = [item]
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise ValueError()
    except (ValueError, KeyError, TypeError, IndexError):
        raise HTTPException(502, "Unexpected provider response structure.")
    return {
        "provider": provider,
        "source": base,
        "query": q,
        "kind": kind,
        "offset": start,
        "limit": limit,
        "retrieved_at": now(),
        "more": more and start + limit <= 9900,
        "records": rows,
    }


def acquire(spec: Acquisition):
    if spec.kind == "fasta":
        check(
            spec.provider in {"ncbi", "ensembl"},
            "FASTA import requires NCBI or Ensembl.",
        )
        check(
            re.fullmatch(r"[A-Za-z0-9_]+(?:\.\d+)?", spec.q),
            "Use one accession or stable ID.",
        )
        if spec.provider == "ncbi":
            url = EUTILS + "efetch.fcgi"
            raw = fetch(
                url,
                {
                    "db": "nuccore",
                    "id": spec.q,
                    "rettype": "fasta",
                    "retmode": "text",
                    "tool": "GeneArk",
                },
                True,
            )
        else:
            url = ENSEMBL + "sequence/id/" + spec.q
            raw = fetch(url, {"content-type": "text/x-fasta"}, True)
        header = raw.split(b"\n", 1)[0][1:].decode(errors="replace").split()
        if not header:
            raise HTTPException(502, "Provider returned an empty FASTA header.")
        resolved = header[0]
        attrs = {
            "provider": spec.provider,
            "source": url,
            "query": spec.q,
            "accession": resolved,
            "retrieved_at": now(),
            "kind": "fasta",
        }
        # Preserve the downloaded bytes even if the optional metadata request is unavailable.
        try:
            if spec.provider == "ncbi":
                record = fetch(
                    EUTILS + "esummary.fcgi",
                    {
                        "db": "nuccore",
                        "id": resolved,
                        "retmode": "json",
                        "tool": "GeneArk",
                    },
                )["result"]
                item = record[record["uids"][0]]
                attrs["species"] = item.get("organism", "")
                if str(item.get("moltype")).lower() == "dna":
                    attrs["molecule"] = "DNA"
            else:
                item = fetch(
                    ENSEMBL + "lookup/id/" + spec.q,
                    {"content-type": "application/json"},
                )
                attrs.update(
                    species=item.get("species", ""),
                    assembly=item.get("assembly_name", ""),
                )
        except (HTTPException, KeyError, IndexError, TypeError, AttributeError):
            attrs["metadata_warning"] = "Supplementary provider metadata unavailable."
        return spec.q + ".fasta", BytesIO(raw), attrs
    page = lookup(spec.provider, spec)
    records = page.pop("records")
    if not records:
        raise HTTPException(404, "No records to import.")

    def collect(*keys):
        return ", ".join(
            dict.fromkeys(str(r[k]) for r in records for k in keys if r.get(k))
        )

    page.update(
        accession=collect(
            "accessionversion",
            "assemblyaccession",
            "run_accession",
            "accession",
            "id",
            "key",
        ),
        doi=collect("doi", "datasetDOI", "datasetDoi"),
        licence=collect("license", "licence"),
        species=collect("scientificName", "scientific_name", "organism", "species"),
        assembly=collect("assemblyaccession", "assembly_name", "assembly"),
    )
    return (
        f"{spec.provider}-{page['kind']}-{spec.offset}.json",
        BytesIO(json.dumps(records, ensure_ascii=False, allow_nan=False).encode()),
        page,
    )
