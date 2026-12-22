"""
Canonical catalog builder for parallel_workflow_cover theory (T2.2b).

Builds certified SAT+UNSAT twin pairs for the canonical DAG topologies defined
in the implementation plan Section 16. Accepts entity-count arguments:

    PYTHONPATH=. python3 generators/parallel_workflow_cover/build_annotated_catalog.py 3 4 5

Each positional argument is an entity count n; all canonical topologies with
that n are solved, gate-checked, and written to the output. Unrecognised n
values are silently skipped.

Output: catalogs/parallel_workflow_cover/canonical.json - JSON array of
certified entries. Each entry contains the full SAT spec plus Antichain_size,
Antichain_members, Chain_cover, ordering, sat_certificate, unsat_certificate
(None - SAT instances only), unsat_twin (the budget-decremented spec), and
solver_agreement.

All topologies must have alpha(G) >= 2. Linear chains (alpha = 1) are excluded
because make_twin would produce workers = 0, violating the workers >= 1 invariant.
"""

import argparse
import copy
import json
from pathlib import Path

from theories.parallel_workflow_cover.certifying_verifier import verify_candidate
from theories.parallel_workflow_cover.solver import ParallelWorkflowCoverTheory
from theories.parallel_workflow_cover.spec_models import (
    CertifiedParallelWorkflowCoverSpec,
)
from verifiers.gates import run_gates

_THEORY = ParallelWorkflowCoverTheory()

_OUT = (
    Path(__file__).parent.parent.parent
    / "catalogs"
    / "parallel_workflow_cover"
    / "canonical.json"
)

# Canonical topologies keyed by entity count n.
# All have alpha(G) >= 2. Linear chains (alpha = 1) are excluded.
_CANONICALS = {
    3: [
        {
            "name": "fan_in_3",
            "entities": ["A", "B", "C"],
            "dependencies": [["A", "C"], ["B", "C"]],
        },
    ],
    4: [
        {
            "name": "diamond_4",
            "entities": ["A", "B", "C", "D"],
            "dependencies": [["A", "B"], ["A", "C"], ["B", "D"], ["C", "D"]],
        },
        {
            "name": "fan_in_4",
            "entities": ["A", "B", "C", "S"],
            "dependencies": [["A", "S"], ["B", "S"], ["C", "S"]],
        },
    ],
    5: [
        {
            "name": "hourglass_5",
            "entities": ["A", "B", "M", "C", "D"],
            "dependencies": [["A", "M"], ["B", "M"], ["M", "C"], ["M", "D"]],
        },
        {
            "name": "two_chains_plus_isolate_5",
            "entities": ["A1", "A2", "B1", "B2", "C"],
            "dependencies": [["A1", "A2"], ["B1", "B2"]],
        },
    ],
    6: [
        {
            "name": "cross_chains_6",
            "entities": ["A1", "A2", "A3", "B1", "B2", "B3"],
            "dependencies": [
                ["A1", "A2"],
                ["A2", "A3"],
                ["B1", "B2"],
                ["B2", "B3"],
                ["A2", "B2"],
            ],
        },
    ],
    7: [
        {
            "name": "cross_chains_7",
            "entities": ["A1", "A2", "A3", "A4", "B1", "B2", "B3"],
            "dependencies": [
                ["A1", "A2"],
                ["A2", "A3"],
                ["A3", "A4"],
                ["B1", "B2"],
                ["B2", "B3"],
                ["A3", "B2"],
            ],
        },
        {
            "name": "three_chain_cross_7",
            "entities": ["A1", "A2", "A3", "B1", "B2", "C1", "C2"],
            "dependencies": [
                ["A1", "A2"],
                ["A2", "A3"],
                ["B1", "B2"],
                ["C1", "C2"],
                ["A1", "B1"],
                ["A2", "B2"],
                ["B2", "C2"],
            ],
        },
    ],
    8: [
        {
            "name": "double_trap_8",
            "entities": ["A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4"],
            "dependencies": [
                ["A1", "A2"],
                ["A2", "A3"],
                ["A3", "A4"],
                ["B1", "B2"],
                ["B2", "B3"],
                ["B3", "B4"],
                ["A2", "B2"],
                ["B3", "A4"],
            ],
        },
        {
            "name": "three_chain_bridge_8",
            "entities": ["A1", "A2", "A3", "B1", "B2", "B3", "C1", "C2"],
            "dependencies": [
                ["A1", "A2"],
                ["A2", "A3"],
                ["B1", "B2"],
                ["B2", "B3"],
                ["C1", "C2"],
                ["A1", "C1"],
                ["C2", "B3"],
                ["A2", "B2"],
            ],
        },
    ],
}


def _format_entry(defn: dict, spec: dict, rec: dict, solver_agreement: str) -> dict:
    entry = copy.deepcopy(spec)
    entry["name"] = defn["name"]
    entry["n"] = len(defn["entities"])
    entry["Antichain_size"] = rec["Antichain_size"]
    entry["Antichain_members"] = copy.deepcopy(rec["Antichain_members"])
    entry["Chain_cover"] = copy.deepcopy(rec["Chain_cover"])
    entry["Order"] = copy.deepcopy(rec["Order"])
    entry["sat_certificate"] = copy.deepcopy(rec["sat_certificate"])
    entry["unsat_certificate"] = None
    entry["sat"] = True
    entry["solver_agreement"] = solver_agreement
    return entry


def _build_entry(defn: dict) -> dict:
    n = len(defn["entities"])

    # Unconstrained solve (workers = n) to compute alpha(G) via Dilworth's theorem
    result_tmp = _THEORY.solve({
        "theory": "parallel_workflow_cover",
        "entities": defn["entities"],
        "dependencies": defn["dependencies"],
        "workers": n,
    })
    if not result_tmp.sat:
        raise RuntimeError(
            f"{defn['name']}: unconstrained solve (workers={n}) returned UNSAT - internal error"
        )
    alpha = result_tmp.formal_record["Antichain_size"]
    if alpha < 2:
        raise RuntimeError(
            f"{defn['name']}: alpha={alpha} < 2; "
            "make_twin would set workers=0, violating workers >= 1"
        )

    # SAT twin: workers = alpha (tightest feasible budget)
    spec = {
        "theory": "parallel_workflow_cover",
        "entities": defn["entities"],
        "dependencies": defn["dependencies"],
        "workers": alpha,
    }
    result_sat = _THEORY.solve(spec)
    if not result_sat.sat:
        raise RuntimeError(
            f"{defn['name']}: expected SAT with workers=alpha={alpha}, got UNSAT"
        )

    # UNSAT twin: workers = alpha - 1
    twin = _THEORY.make_twin(spec)
    result_unsat = _THEORY.solve(twin)
    if result_unsat.sat:
        raise RuntimeError(
            f"{defn['name']}: expected UNSAT twin (workers={twin['workers']}), got SAT"
        )

    gate = run_gates(spec, result_sat, result_unsat)
    if not gate.passed:
        raise RuntimeError(f"{defn['name']}: gate chain failed at gate {gate.gate}")

    entry = _format_entry(defn, spec, result_sat.formal_record, "NetworkX")
    ok, reason = verify_candidate(entry)
    if not ok:
        raise RuntimeError(
            f"{defn['name']}: certifying verifier rejected entry: {reason}"
        )
    # unsat_twin added after validation: CertifiedParallelWorkflowCoverSpec has extra="forbid"
    validated = CertifiedParallelWorkflowCoverSpec.model_validate(entry).model_dump(mode="json")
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
        description="Build parallel_workflow_cover canonical catalog."
    )
    parser.add_argument(
        "n", nargs="*", type=int,
        help="Entity counts to build. Default: 3 4 5 6 7 8",
    )
    args = parser.parse_args()
    ns = args.n if args.n else sorted(_CANONICALS.keys())

    print(f"Building parallel_workflow_cover canonical catalog for n={ns} ...")
    entries = build(ns)
    for entry in entries:
        print(
            f"  certified  {entry['name']}  n={entry['n']}"
            f"  alpha={entry['Antichain_size']}  workers={entry['workers']}"
        )

    _OUT.parent.mkdir(parents=True, exist_ok=True)
    _OUT.write_text(json.dumps(entries, indent=2, ensure_ascii=True) + "\n")
    print(f"\n  -> {_OUT}  ({len(entries)} entries)")
