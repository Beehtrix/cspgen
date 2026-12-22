"""
Canonical catalog builder for weighted_exclusion theory (T1.2b).

Builds certified SAT+UNSAT twin pairs for canonical weighted bipartite graph
topologies. Accepts vertex-count arguments so it integrates with the project
Makefile:

    PYTHONPATH=. python3 generators/weighted_exclusion/build_annotated_catalog.py 3 4 5

Each positional argument is a vertex count n; all canonical topologies with that
n are solved, gate-checked, certified, and written to the output. Unrecognised
n values are silently skipped.

Output: catalogs/weighted_exclusion/canonical.json - JSON array of flat
CertifiedWeightedExclusionSpec entries (SAT and UNSAT entries interleaved).
"""

import argparse
import json
from pathlib import Path

from generators.weighted_exclusion.backward_synthesizer import (
    _bf_cross_check,
    _certify,
    _certify_unsat,
)
from theories.weighted_exclusion.certifying_verifier import verify_candidate
from theories.weighted_exclusion.solver import WeightedExclusionTheory
from theories.weighted_exclusion.spec_models import CertifiedWeightedExclusionSpec
from theories.weighted_exclusion.verifier import verify
from verifiers.gates import run_gates

_THEORY = WeightedExclusionTheory()

_OUT = (
    Path(__file__).parent.parent.parent
    / "catalogs"
    / "weighted_exclusion"
    / "canonical.json"
)

# Canonical topologies keyed by vertex count n.
# All have cut_weight > 0 so make_twin is always defined.
_CANONICALS: dict[int, list[dict]] = {
    3: [
        {
            "name": "path_3_unit",
            "entities": ["a", "b", "c"],
            "conflicts": [["a", "b"], ["b", "c"]],
            "weights": {"a": 1.0, "b": 1.0, "c": 1.0},
        },
    ],
    4: [
        {
            "name": "star_k1_3_unit",
            "entities": ["c", "a", "b", "d"],
            "conflicts": [["c", "a"], ["c", "b"], ["c", "d"]],
            "weights": {"c": 1.0, "a": 1.0, "b": 1.0, "d": 1.0},
        },
        {
            "name": "k22_unit",
            "entities": ["a", "b", "c", "d"],
            "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
            "weights": {"a": 1.0, "b": 1.0, "c": 1.0, "d": 1.0},
        },
        {
            "name": "k22_weighted",
            "entities": ["a", "b", "c", "d"],
            "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
            "weights": {"a": 3.0, "b": 3.0, "c": 1.0, "d": 1.0},
        },
        {
            "name": "disjoint_k2_pair_unit",
            "entities": ["a", "b", "c", "d"],
            "conflicts": [["a", "b"], ["c", "d"]],
            "weights": {"a": 1.0, "b": 1.0, "c": 1.0, "d": 1.0},
        },
        {
            "name": "path_4_weighted_bridge",
            "entities": ["a", "b", "c", "d"],
            "conflicts": [["a", "b"], ["b", "c"], ["c", "d"]],
            "weights": {"a": 3.0, "b": 1.0, "c": 1.0, "d": 3.0},
        },
    ],
    5: [
        {
            "name": "k23_unit",
            "entities": ["a", "b", "c", "d", "e"],
            "conflicts": [
                ["a", "c"],
                ["a", "d"],
                ["a", "e"],
                ["b", "c"],
                ["b", "d"],
                ["b", "e"],
            ],
            "weights": {"a": 1.0, "b": 1.0, "c": 1.0, "d": 1.0, "e": 1.0},
        },
    ],
    6: [
        {
            "name": "weighted_bridge_6",
            "entities": ["a", "b", "c", "d", "e", "f"],
            "conflicts": [["a", "b"], ["b", "c"], ["c", "d"], ["b", "e"], ["c", "f"]],
            "weights": {"a": 3.0, "b": 1.5, "c": 1.5, "d": 3.0, "e": 2.5, "f": 2.5},
        },
        {
            "name": "weighted_double_star_6",
            "entities": ["a", "b", "c", "d", "e", "f"],
            "conflicts": [
                ["a", "d"],
                ["a", "e"],
                ["a", "f"],
                ["b", "d"],
                ["c", "d"],
                ["b", "e"],
            ],
            "weights": {"a": 2.0, "b": 3.0, "c": 3.0, "d": 1.5, "e": 1.0, "f": 3.0},
        },
    ],
    7: [
        {
            "name": "weighted_asymmetric_7",
            "entities": ["a", "b", "c", "d", "e", "f", "g"],
            "conflicts": [
                ["a", "d"],
                ["a", "e"],
                ["a", "f"],
                ["a", "g"],
                ["b", "d"],
                ["b", "e"],
                ["c", "d"],
                ["c", "f"],
            ],
            "weights": {
                "a": 1.5,
                "b": 2.5,
                "c": 2.5,
                "d": 1.5,
                "e": 0.5,
                "f": 0.5,
                "g": 3.5,
            },
        },
    ],
}


def _finalize_entry(entry: dict, name: str) -> dict:
    payload = {**entry, "name": name, "twin_path": None}
    validated = CertifiedWeightedExclusionSpec.model_validate(payload).model_dump(
        mode="json"
    )
    ok_cand, reason = verify_candidate(validated)
    if not ok_cand:
        raise RuntimeError(f"{name}: verify_candidate failed: {reason}")
    if not verify(validated, require_cert=True):
        raise RuntimeError(f"{name}: verifier.verify(require_cert=True) failed")
    return validated


def _build_pair(defn: dict) -> list[dict]:
    base = {
        "theory": "weighted_exclusion",
        "entities": defn["entities"],
        "conflicts": defn["conflicts"],
        "weights": defn["weights"],
    }

    # Unconstrained solve to compute tau_w(G)
    unconstrained = {**base, "budget": sum(defn["weights"].values())}
    result_tmp = _THEORY.solve(unconstrained)
    if not result_tmp.sat:
        raise RuntimeError(
            f"{defn['name']}: unconstrained solve returned UNSAT - internal error"
        )
    cut_weight = result_tmp.formal_record["cut_weight"]
    if cut_weight <= 0:
        raise RuntimeError(
            f"{defn['name']}: cut_weight={cut_weight} <= 0; make_twin requires > 0"
        )

    # SAT twin: budget = cut_weight (tightest feasible budget)
    spec = {**base, "budget": cut_weight}
    result_sat = _THEORY.solve(spec)
    if not result_sat.sat:
        raise RuntimeError(
            f"{defn['name']}: expected SAT with budget={cut_weight}, got UNSAT"
        )

    # UNSAT twin: via make_twin
    twin = _THEORY.make_twin(spec)
    result_unsat = _THEORY.solve(twin)
    if result_unsat.sat:
        raise RuntimeError(
            f"{defn['name']}: expected UNSAT twin (budget={twin['budget']}), got SAT"
        )

    gate = run_gates(spec, result_sat, result_unsat)
    if not gate.passed:
        raise RuntimeError(f"{defn['name']}: gate chain failed at gate {gate.gate}")

    bf_ok, agreement = _bf_cross_check(spec, twin, cut_weight)
    if not bf_ok:
        raise RuntimeError(f"{defn['name']}: BF cross-check failed")

    sat_entry = _finalize_entry(
        _certify(spec, result_sat, solver_agreement=agreement),
        f"{defn['name']}_sat",
    )
    unsat_entry = _finalize_entry(
        _certify_unsat(twin, result_unsat, solver_agreement=agreement),
        f"{defn['name']}_unsat",
    )
    return [sat_entry, unsat_entry]


def build(ns: list[int]) -> list[dict]:
    entries: list[dict] = []
    for n in ns:
        for defn in _CANONICALS.get(n, []):
            entries.extend(_build_pair(defn))
    return entries


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Build weighted_exclusion canonical catalog."
    )
    parser.add_argument(
        "n",
        nargs="*",
        type=int,
        help="Entity counts to build. Default: 3 4 5 6 7",
    )
    args = parser.parse_args()
    ns = args.n if args.n else sorted(_CANONICALS.keys())

    print(f"Building weighted_exclusion canonical catalog for n={ns} ...")
    entries = build(ns)
    for entry in entries:
        print(
            f"  certified  {entry['name']}  n={entry['n']}"
            f"  sat={entry['sat']}  cut_weight={entry['cut_weight']}"
            f"  budget={entry['budget']}"
        )

    _OUT.parent.mkdir(parents=True, exist_ok=True)
    _OUT.write_text(
        json.dumps(entries, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    print(f"\n  -> {_OUT}  ({len(entries)} entries)")
