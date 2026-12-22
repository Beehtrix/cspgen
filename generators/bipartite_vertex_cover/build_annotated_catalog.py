"""
Canonical catalog builder for bipartite_vertex_cover theory (T1.1).

Builds certified SAT+UNSAT twin pairs for the canonical bipartite graph topologies
defined in the implementation plan Section 12. Accepts vertex-count arguments so it
integrates with the project Makefile:

    make catalog THEORY=bipartite_vertex_cover N='3 4 5'

Each positional argument is a vertex count n; all canonical topologies with that n
are solved, gate-checked, and written to the output. Unrecognised n values are
silently skipped.

Output: catalogs/bipartite_vertex_cover/canonical.json - JSON array of certified
entries. Each entry contains the full SAT spec plus tau, Vertex_cover, Max_matching,
sat_certificate, unsat_certificate (None - SAT instances only), sat, n,
solver_agreement, name, and unsat_twin.

All topologies must have tau(G) >= 1. Empty graphs (tau=0) are excluded because
make_twin raises ValueError. Topologies with tau=1 produce unsat_twin with k=0;
the twin is stored as a raw dict and not validated against CertifiedBipartiteVertexCoverSpec.
"""

import argparse
import copy
import json
from pathlib import Path

from theories.bipartite_vertex_cover.solver import BipartiteVertexCoverTheory
from theories.bipartite_vertex_cover.spec_models import (
    CertifiedBipartiteVertexCoverSpec,
)
from verifiers.gates import run_gates

_THEORY = BipartiteVertexCoverTheory()

_OUT = (
    Path(__file__).parent.parent.parent
    / "catalogs"
    / "bipartite_vertex_cover"
    / "canonical.json"
)

# Canonical topologies keyed by vertex count n.
# All have tau >= 1. Empty graphs (tau=0) are excluded because make_twin raises ValueError.
_CANONICALS = {
    3: [
        {
            "name": "path_3",
            "vertices": ["a", "b", "c"],
            "edges": [["a", "b"], ["b", "c"]],
        },
    ],
    4: [
        {
            "name": "star_k1_3",
            "vertices": ["c", "a", "b", "d"],
            "edges": [["c", "a"], ["c", "b"], ["c", "d"]],
        },
        {
            "name": "k22",
            "vertices": ["a", "b", "c", "d"],
            "edges": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        },
        {
            "name": "disjoint_k2_pair",
            "vertices": ["a", "b", "c", "d"],
            "edges": [["a", "b"], ["c", "d"]],
        },
    ],
    5: [
        {
            "name": "k23",
            "vertices": ["a", "b", "c", "d", "e"],
            "edges": [
                ["a", "c"], ["a", "d"], ["a", "e"],
                ["b", "c"], ["b", "d"], ["b", "e"],
            ],
        },
    ],
    6: [
        {
            "name": "double_star_6",
            "vertices": ["a", "b", "c", "d", "e", "f"],
            "edges": [
                ["a", "d"], ["a", "e"], ["a", "f"],
                ["b", "d"], ["c", "d"],
            ],
        },
    ],
    7: [
        {
            "name": "double_star_7",
            "vertices": ["a", "b", "c", "d", "e", "f", "g"],
            "edges": [
                ["a", "d"], ["a", "e"], ["a", "f"], ["a", "g"],
                ["b", "d"], ["c", "d"],
            ],
        },
    ],
    8: [
        {
            "name": "double_star_8",
            "vertices": ["a", "b", "c", "d", "e", "f", "g", "h"],
            "edges": [
                ["a", "e"], ["a", "f"], ["a", "g"], ["a", "h"],
                ["b", "e"], ["c", "e"], ["d", "e"],
            ],
        },
        {
            "name": "split_cycle_8",
            "vertices": ["a", "b", "c", "d", "e", "f", "g", "h"],
            "edges": [
                ["a", "e"], ["a", "f"], ["a", "g"],
                ["b", "e"], ["b", "g"], ["b", "h"],
                ["c", "e"], ["d", "e"],
            ],
        },
        {
            "name": "split_web_8",
            "vertices": ["a", "b", "c", "d", "e", "f", "g", "h"],
            "edges": [
                ["a", "e"], ["a", "f"], ["a", "g"], ["a", "h"],
                ["b", "e"], ["b", "f"], ["b", "h"],
                ["c", "e"], ["d", "e"],
            ],
        },
    ],
}


def _format_entry(spec: dict, rec: dict, solver_agreement: str) -> dict:
    tau = rec["tau"]
    k = spec["k"]
    entry = copy.deepcopy(spec)
    entry["tau"] = tau
    entry["Vertex_cover"] = copy.deepcopy(rec["Vertex_cover"])
    raw_matching = rec["Max_matching"] or []
    entry["Max_matching"] = sorted(
        (sorted(e) for e in raw_matching), key=lambda e: (e[0], e[1])
    )
    entry["sat_certificate"] = {
        "type": "vertex_cover",
        "cover": copy.deepcopy(rec["Vertex_cover"]),
        "proof": f"Koenig: |C|={tau}=tau(G)<={k}",
    }
    entry["unsat_certificate"] = None
    entry["sat"] = True
    entry["n"] = len(spec["vertices"])
    entry["twin_path"] = None
    entry["solver_agreement"] = solver_agreement
    return entry


def _build_entry(defn: dict) -> dict:
    n = len(defn["vertices"])

    # Unconstrained solve (k=n) to compute tau(G) via Koenig's theorem
    result_tmp = _THEORY.solve({
        "theory": "bipartite_vertex_cover",
        "vertices": defn["vertices"],
        "edges": defn["edges"],
        "k": n,
    })
    if not result_tmp.sat:
        raise RuntimeError(
            f"{defn['name']}: unconstrained solve (k={n}) returned UNSAT - internal error"
        )
    tau = result_tmp.formal_record["tau"]
    if tau == 0:
        raise RuntimeError(
            f"{defn['name']}: tau=0; make_twin would raise ValueError"
        )

    # SAT twin: k=tau (tightest feasible budget)
    spec = {
        "theory": "bipartite_vertex_cover",
        "vertices": defn["vertices"],
        "edges": defn["edges"],
        "k": tau,
    }
    result_sat = _THEORY.solve(spec)
    if not result_sat.sat:
        raise RuntimeError(
            f"{defn['name']}: expected SAT with k=tau={tau}, got UNSAT"
        )

    # UNSAT twin: k=tau-1 (via make_twin)
    twin = _THEORY.make_twin(spec)
    result_unsat = _THEORY.solve(twin)
    if result_unsat.sat:
        raise RuntimeError(
            f"{defn['name']}: expected UNSAT twin (k={twin['k']}), got SAT"
        )

    gate = run_gates(spec, result_sat, result_unsat)
    if not gate.passed:
        raise RuntimeError(f"{defn['name']}: gate chain failed at gate {gate.gate}")

    entry = _format_entry(spec, result_sat.formal_record, "NetworkX+Z3+BF")
    # name and unsat_twin are not in CertifiedBipartiteVertexCoverSpec (extra="forbid");
    # add them after model validation
    validated = CertifiedBipartiteVertexCoverSpec.model_validate(entry).model_dump(mode="json")
    validated["name"] = defn["name"]
    validated["unsat_twin"] = copy.deepcopy(twin)
    return validated


def build(ns: list[int]) -> list[dict]:
    entries = []
    for n in ns:
        for defn in _CANONICALS.get(n, []):
            entries.append(_build_entry(defn))
    return entries


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Build bipartite_vertex_cover canonical catalog."
    )
    parser.add_argument(
        "n", nargs="*", type=int,
        help="Vertex counts to build. Default: 3 4 5 6 7 8",
    )
    args = parser.parse_args()
    ns = args.n if args.n else sorted(_CANONICALS.keys())

    print(f"Building bipartite_vertex_cover canonical catalog for n={ns} ...")
    entries = build(ns)
    for entry in entries:
        print(
            f"  certified  {entry['name']}  n={entry['n']}"
            f"  tau={entry['tau']}  k={entry['k']}"
        )

    _OUT.parent.mkdir(parents=True, exist_ok=True)
    _OUT.write_text(
        json.dumps(entries, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    print(f"\n  -> {_OUT}  ({len(entries)} entries)")
