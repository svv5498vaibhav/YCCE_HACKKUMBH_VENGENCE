"""Neutral diploid independent-locus demonstration. All draws use local PCG64 generators."""

from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from .genotypes import Panel, check

ENGINE = "GeneArk independent-locus Mendelian simulator"
VERSION = "1.0"


class Cross(BaseModel):
    model_config = ConfigDict(extra="forbid")
    parents: tuple[str, str]
    seed: int = Field(42, ge=0, le=2147483647)


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    founders: list[str] = Field(max_length=12)
    donors: list[str] = Field(default_factory=list, max_length=100)
    donor_fraction: float = Field(0.1, ge=0, le=0.5)
    size: int = Field(48, ge=12, le=250)
    generations: Literal[50, 100] = 50
    replicates: int = Field(5, ge=1, le=10)
    seed: int = Field(42, ge=0, le=2147483647)


def probabilities(a, b):
    """A is the reference allele and a the alternative. Input values are alternate copy counts."""
    if a < 0 or b < 0:
        return None
    x, y = float(a) / 2, float(b) / 2
    return {"AA": (1 - x) * (1 - y), "Aa": x * (1 - y) + (1 - x) * y, "aa": x * y}


def assessment(calls):
    known = calls >= 0
    n = int(known.sum())
    het = int((calls == 1).sum())
    return {
        "called": n,
        "heterozygous": het,
        "homozygous": n - het,
        "missing": int((~known).sum()),
        "observed_heterozygosity": het / n if n else None,
    }


def indices(panel, names):
    index = {v: i for i, v in enumerate(panel.samples)}
    check(len(set(names)) == len(names), "Choose distinct individuals.")
    check(all(v in index for v in names), "Unknown individual in this dataset.")
    rows = panel.calls[[index[v] for v in names]]
    check(
        all(np.any(r >= 0) for r in rows),
        "Every selected sample needs at least one called locus.",
    )
    return rows


def offspring(panel: Panel, request: Cross):
    check(
        len(panel.loci) <= 50000,
        "For individual offspring reports, select a panel of up to 50,000 loci.",
    )
    parents = indices(panel, request.parents)
    rng = np.random.default_rng(request.seed)
    draws = (rng.random(parents.shape) < parents / 2).astype(np.int8)
    missing = (parents < 0).any(axis=0)
    child = draws.sum(axis=0)
    child[missing] = -1
    outcomes = []
    for i, key in enumerate(panel.loci):
        a, b = parents[:, i]
        alleles = key.split(":")[-2:]
        outcomes.append(
            {
                "locus": key,
                "parents": [None if x < 0 else ("AA", "Aa", "aa")[x] for x in (a, b)],
                "probabilities": probabilities(a, b),
                "genotype": None if missing[i] else ("AA", "Aa", "aa")[child[i]],
                "inherited": [
                    None if parent < 0 else alleles[draws[j, i]]
                    for j, parent in enumerate((a, b))
                ],
            }
        )
    return {
        "offspring": assessment(child),
        "parents": [assessment(r) for r in parents],
        "missing_loci": [panel.loci[i] for i in np.flatnonzero(missing)],
        "outcomes": outcomes,
        "assumptions": "A = REF, a = ALT at each locus. One independent transmission per parent, no mutation. Missing parental calls leave the child uncalled. Each summary uses its own called loci. No fitness inference.",
    }


def measures(pop):
    frequencies = pop.mean(axis=0) / 2
    observed = float((pop == 1).mean())
    expected = float((2 * frequencies * (1 - frequencies)).mean())
    return {
        "size": len(pop),
        "observed": observed,
        "expected": expected,
        "f_is": 1 - observed / expected if expected else None,
        "segregating": int(((frequencies > 0) & (frequencies < 1)).sum()),
        "alt_frequencies": frequencies.round(7).tolist(),
    }


def simulate(panel: Panel, request: Scenario):
    check(
        int((panel.calls >= 0).any(axis=1).sum()) >= 12,
        "Fewer than 12 eligible founders in this panel.",
    )
    check(
        len(request.founders) == 12 and len(set(request.founders)) == 12,
        "Choose exactly 12 distinct eligible founders.",
    )
    check(
        not set(request.founders).intersection(request.donors),
        "Donors must be separate from the 12 founders.",
    )
    check(
        request.donor_fraction == 0 or request.donors,
        "Select at least one donor or set donor contribution to zero.",
    )
    chosen = indices(panel, request.founders + request.donors)
    complete = np.flatnonzero((chosen >= 0).all(axis=0))
    check(
        complete.size,
        "No jointly called markers. Select individuals with overlapping calls.",
    )
    loci = complete[
        np.linspace(0, len(complete) - 1, min(len(complete), 128), dtype=int)
    ]
    selected = chosen[:, loci]
    initial = selected[:12]
    donors = selected[12:]
    n = request.size
    k = int(request.donor_fraction * 2 * n + 0.5)
    check(
        k or not request.donor_fraction,
        "Requested contribution rounds to zero. Increase population size or donor contribution.",
    )
    traces = []
    for rep in range(request.replicates):
        # Shared parent indices and meiosis draws isolate donor replacement between paired paths.
        rng = np.random.default_rng([request.seed, rep, 0])
        donor_rng = np.random.default_rng([request.seed, rep, 1])
        current = {"random": initial, "managed": initial}
        trace = {name: [measures(initial)] for name in current}
        for _ in range(request.generations):
            count = len(current["random"])
            first = rng.integers(count, size=n)
            second = (first + rng.integers(1, count, size=n)) % count
            gametes = rng.random((2, n, len(loci)))
            for name, pop in current.items():
                pairs = pop[np.stack((first, second))]
                if name == "managed" and k:
                    # Offspring slots are exchangeable; exactly k have one external parent.
                    slots = donor_rng.choice(n, k, replace=False)
                    pairs[1, slots] = donors[donor_rng.integers(len(donors), size=k)]
                children = (gametes < pairs / 2).sum(axis=0, dtype=np.int8)
                current[name] = children
                trace[name].append(measures(children))
        traces.append(trace)
    summaries = {}
    for name in ("random", "managed"):
        rows = []
        for g in range(request.generations + 1):
            items = [rep[name][g] for rep in traces]
            obs = [r["observed"] for r in items]
            rows.append(
                {
                    "generation": g,
                    "size": items[0]["size"],
                    "observed": float(np.mean(obs)),
                    "low": min(obs),
                    "high": max(obs),
                    "expected": float(np.mean([r["expected"] for r in items])),
                    "segregating": float(np.mean([r["segregating"] for r in items])),
                }
            )
        summaries[name] = rows
    return {
        "series": summaries,
        "replicate_traces": traces,
        "markers": [panel.loci[i] for i in loci],
        "excluded_missing": len(panel.loci) - len(complete),
        "excluded_by_cap": len(complete) - len(loci),
        "donor_crosses": k,
        "realized_parent_fraction": k / (2 * n),
        "assumptions": [
            "Generation 0 contains the same 12 founders in both arms. Nonoverlapping generations, uniform random mating with replacement across pairs, no selfing.",
            "Managed mating replaces one parent in the stated number of crosses each generation. External donors are sampled uniformly with replacement from a fixed panel. Contribution is parental slots, not cumulative ancestry.",
            "Diploid autosomes, independent segregation, free recombination between markers, no mutation, selection, fitness model or pedigree tracking.",
            "Both arms use the same complete-case loci, at most 128 evenly spaced by file order. Monomorphic sites are retained. No imputation.",
            "Observed diversity is the fraction of heterozygous calls. Expected diversity is mean 2p(1-p). F_IS = 1 - observed/expected, undefined at zero expected diversity. This is not pedigree inbreeding.",
            "PCG64 paired replicates share resident mating and transmission draws. Bands are the range of replicate outcomes, not confidence intervals. Simulations are illustrative, not forecasts.",
        ],
    }
