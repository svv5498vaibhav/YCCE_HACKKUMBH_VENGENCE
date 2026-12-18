"""Pairwise alignment checks and deterministic, one-based difference calls."""

from io import StringIO

from Bio import AlignIO
from Bio.Align import substitution_matrices

PROTEIN = frozenset("ACDEFGHIKLMNPQRSTVWY")
NUCLEOTIDES = frozenset("ACGTU")
BLOSUM = substitution_matrices.load("BLOSUM62")


def parse_alignment(text, inputs):
    alignment = AlignIO.read(StringIO(text), "fasta")
    if len(alignment) != 2 or [r.id for r in alignment] != ["reference", "query"]:
        raise ValueError("Unexpected MAFFT record count or order.")
    rows = [str(r.seq).upper() for r in alignment]
    for row, original in zip(rows, inputs, strict=True):
        if row.replace("-", "") != original:
            raise ValueError(
                "Ungapped MAFFT output differs from the supplied sequence."
            )
    return rows


def compare(rows, protein=False):
    ref, query = rows
    alphabet = PROTEIN if protein else NUCLEOTIDES
    conserved = similar = uncertain = gaps = ref_pos = 0
    events = []
    for col, (a, b) in enumerate(zip(ref, query, strict=True), 1):
        ref_pos += a != "-"
        if a == b == "-":
            raise ValueError("MAFFT returned an all-gap column.")
        ambiguous = any(x != "-" and x not in alphabet for x in (a, b))
        uncertain += ambiguous
        if a == b:
            if not ambiguous:
                conserved += 1
                similar += 1
            continue
        if "-" in (a, b):
            gaps += 1
            kind = "insertion" if a == "-" else "deletion"
            if events and events[-1]["kind"] == kind and events[-1]["end"] == col - 1:
                previous = events[-1]
                previous["end"] = col
                if ambiguous:
                    previous["evidence"] = "uncertain"
                continue
        else:
            kind = "substitution" if protein or ambiguous else "SNP candidate"
            if protein and not ambiguous and BLOSUM[a, b] > 0:
                similar += 1
        events.append(
            {
                "start": col,
                "end": col,
                "kind": kind,
                "reference_record_position": ref_pos if a != "-" else None,
                "evidence": "uncertain" if ambiguous else "observed",
                "consequences": [],
            }
        )
    for event in events:
        span = slice(event["start"] - 1, event["end"])
        event.update(reference=ref[span], query=query[span])
        if event["kind"] in ("insertion", "deletion") and (
            event["start"] == 1 or event["end"] == len(ref)
        ):
            event["evidence"] = "uncertain"
    length = len(ref)
    variable = sum(a != b for a, b in zip(ref, query, strict=True))
    return {
        "aligned_length": length,
        "conserved_columns": conserved,
        "variable_columns": variable,
        "ambiguous_columns": uncertain,
        "gap_columns": gaps,
        "reference_gaps": ref.count("-"),
        "query_gaps": query.count("-"),
        "identity_percent": round(100 * conserved / length, 4),
        "similarity_percent": round(100 * similar / length, 4),
        "difference_count": len(events),
    }, events
