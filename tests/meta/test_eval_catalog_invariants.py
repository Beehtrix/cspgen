"""Meta invariants for the canonical eval catalog, zero-slack twins, dedup, and oracle pilot."""

from __future__ import annotations

import json
import math
import warnings
from pathlib import Path
from typing import Any

from scripts.eval.run_receiver_pilot import EvalItem, load_canonical_suite, run_pilot
from scripts.training.build_curriculum_dataset import build_curriculum_dataset
from theories.base import load_theory
from theories.dedup import DedupIndex, fingerprint_spec

_EXPECTED_CORE_THEORIES: frozenset[str] = frozenset({
    "pair_exclusion",
    "bipartite_vertex_cover",
    "weighted_exclusion",
    "step_precedence",
    "critical_path_scheduling",
    "parallel_workflow_cover",
    "binary_clause_logic",
    "temporal_clause_logic",
})

_SCALAR_PORT_AND_THRESHOLD_KEY: dict[str, tuple[str, str]] = {
    "bipartite_vertex_cover": ("k", "tau"),
    "weighted_exclusion": ("budget", "cut_weight"),
    "critical_path_scheduling": ("deadline", "critical_path_length"),
    "parallel_workflow_cover": ("workers", "Antichain_size"),
    "pair_exclusion": ("capacity", "tau"),
}

_NONTRIVIAL_START_INDEX: dict[str, int] = {
    "bipartite_vertex_cover": 5,
    "weighted_exclusion": 7,
    "critical_path_scheduling": 5,
    "parallel_workflow_cover": 5,
    "pair_exclusion": 5,
}


def _group_pairs_by_theory(
    items: list[EvalItem],
) -> dict[str, list[tuple[EvalItem, EvalItem]]]:
    by_theory: dict[str, list[EvalItem]] = {}
    for item in items:
        by_theory.setdefault(item.theory, []).append(item)
    paired: dict[str, list[tuple[EvalItem, EvalItem]]] = {}
    for theory_name, theory_items in by_theory.items():
        sats = [item for item in theory_items if item.expected_sat]
        unsats = [item for item in theory_items if not item.expected_sat]
        assert len(sats) == len(unsats)
        paired[theory_name] = list(zip(sats, unsats, strict=True))
    return paired


def _assert_finite_number(value: Any, label: str) -> float:
    assert not isinstance(value, bool), f"{label} must not be bool"
    assert isinstance(value, (int, float)), f"{label} must be int or float, got {type(value)}"
    fval = float(value)
    assert math.isfinite(fval), f"{label} must be finite, got {value!r}"
    return fval


def test_canonical_suite_has_balanced_ten_pairs_per_theory() -> None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        items = load_canonical_suite(level=0, include_macro_dag=False, per_theory_pairs=10)
    shortfall_warnings = [w for w in caught if issubclass(w.category, UserWarning)]
    assert shortfall_warnings == []
    assert len(items) == 160

    paired = _group_pairs_by_theory(items)
    assert set(paired.keys()) == _EXPECTED_CORE_THEORIES
    for theory_name, pairs in paired.items():
        assert len(pairs) == 10, f"{theory_name} expected 10 pairs, got {len(pairs)}"
        assert all(sat_item.expected_sat for sat_item, _ in pairs)
        assert all(not unsat_item.expected_sat for _, unsat_item in pairs)


def test_scalar_bounded_eval_pairs_are_zero_slack_and_minimal_deficit() -> None:
    items = load_canonical_suite(level=0, include_macro_dag=False, per_theory_pairs=10)
    paired = _group_pairs_by_theory(items)

    for theory_name, (in_port, threshold_key) in _SCALAR_PORT_AND_THRESHOLD_KEY.items():
        theory = load_theory(theory_name)
        assert theory.has_scalar_bound() is True
        for idx, (sat_item, unsat_item) in enumerate(paired[theory_name]):
            sat_res = theory.solve(sat_item.spec)
            unsat_res = theory.solve(unsat_item.spec)
            assert sat_res.sat is True, f"{theory_name}[{idx}] SAT spec solved UNSAT"
            assert unsat_res.sat is False, f"{theory_name}[{idx}] UNSAT spec solved SAT"

            sat_bound = theory.scalar_bound(sat_item.spec)
            unsat_bound = theory.scalar_bound(unsat_item.spec)
            threshold_val = theory.target_threshold(in_port)
            record_threshold = sat_res.formal_record[threshold_key]
            twin = theory.make_twin(sat_item.spec, deficit=1)
            twin_res = theory.solve(twin)
            assert twin_res.sat is False, f"{theory_name}[{idx}] deficit=1 twin solved SAT"

            if theory_name == "weighted_exclusion":
                sat_f = _assert_finite_number(sat_bound, "sat_bound")
                unsat_f = _assert_finite_number(unsat_bound, "unsat_bound")
                cut_weight = _assert_finite_number(record_threshold, "cut_weight")
                thresh_f = _assert_finite_number(threshold_val, "threshold")
                assert math.isclose(sat_f, cut_weight, rel_tol=0.0, abs_tol=1e-9)
                assert math.isclose(sat_f, thresh_f, rel_tol=0.0, abs_tol=1e-9)
                assert math.isclose(sat_f - unsat_f, 1.0, rel_tol=0.0, abs_tol=1e-9)
                twin_budget = _assert_finite_number(twin["budget"], "twin_budget")
                unsat_budget = _assert_finite_number(unsat_item.spec["budget"], "unsat_budget")
                assert math.isclose(twin_budget, unsat_budget, rel_tol=0.0, abs_tol=1e-9)
            else:
                assert not isinstance(sat_bound, bool) and isinstance(sat_bound, int)
                assert not isinstance(unsat_bound, bool) and isinstance(unsat_bound, int)
                assert not isinstance(threshold_val, bool) and isinstance(threshold_val, int)
                assert not isinstance(record_threshold, bool) and isinstance(record_threshold, int)
                assert sat_bound == threshold_val == record_threshold
                assert sat_bound - unsat_bound == 1
                assert theory.scalar_bound(twin) == unsat_bound


def test_newly_added_scalar_bounded_pairs_pass_gate_4_nontriviality() -> None:
    items = load_canonical_suite(level=0, include_macro_dag=False, per_theory_pairs=10)
    paired = _group_pairs_by_theory(items)

    for theory_name, start_idx in _NONTRIVIAL_START_INDEX.items():
        theory = load_theory(theory_name)
        pairs = paired[theory_name]
        assert len(pairs) > start_idx
        for idx in range(start_idx, len(pairs)):
            sat_item, _ = pairs[idx]
            lower = _assert_finite_number(theory.trivial_unsat_bound(sat_item.spec), "trivial_unsat_bound")
            bound = _assert_finite_number(theory.scalar_bound(sat_item.spec), "scalar_bound")
            upper = _assert_finite_number(theory.trivial_sat_bound(sat_item.spec), "trivial_sat_bound")
            assert lower < bound < upper, (
                f"{theory_name}[{idx}] ({sat_item.item_id}) failed Gate 4 non-triviality: "
                f"{lower} < {bound} < {upper}"
            )


def test_eval_pool_structural_uniqueness_and_zero_dedup_collisions() -> None:
    items = load_canonical_suite(level=0, include_macro_dag=False, per_theory_pairs=10)
    paired = _group_pairs_by_theory(items)

    all_dedup_hashes: set[str] = set()
    for theory_name, pairs in paired.items():
        num_pairs = len(pairs)
        sat_struct_hashes = {fingerprint_spec(sat_item.spec).structure_hash for sat_item, _ in pairs}
        unsat_struct_hashes = {
            fingerprint_spec(unsat_item.spec).structure_hash for _, unsat_item in pairs
        }
        assert len(sat_struct_hashes) == num_pairs, (
            f"{theory_name} SAT structure hash collision: {len(sat_struct_hashes)}/{num_pairs}"
        )
        assert len(unsat_struct_hashes) == num_pairs, (
            f"{theory_name} UNSAT structure hash collision: {len(unsat_struct_hashes)}/{num_pairs}"
        )

        theory_dedup_hashes = {
            fingerprint_spec(item.spec).dedup_hash
            for pair in pairs
            for item in pair
        }
        assert len(theory_dedup_hashes) == 2 * num_pairs, (
            f"{theory_name} dedup_hash collision: {len(theory_dedup_hashes)}/{2 * num_pairs}"
        )
        all_dedup_hashes.update(theory_dedup_hashes)

    assert len(all_dedup_hashes) == len(items)


def test_training_batch_has_zero_overlap_with_held_out_dedup_index(tmp_path: Path) -> None:
    dedup_index = DedupIndex.from_repo_held_out()
    manifest = build_curriculum_dataset(
        seed=42,
        pairs_per_theory=1,
        pairs_per_motif=0,
        output_dir=tmp_path,
    )
    assert manifest["total_records"] == 16

    checked_records = 0
    for shard_meta in manifest["shards"]:
        shard_path = tmp_path / str(shard_meta["filename"])
        for line in shard_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            assert not dedup_index.is_held_out(record["spec"]), (
                f"Training record {record.get('id')} overlaps held-out catalog"
            )
            checked_records += 1
    assert checked_records == 16


def test_offline_oracle_with_unsat_cert_passes_all_160_items() -> None:
    items = load_canonical_suite(
        level=2,
        include_macro_dag=False,
        per_theory_pairs=10,
        theme="logistics",
    )
    assert len(items) == 160
    report = run_pilot(
        items,
        "oracle",
        oracle=True,
        require_unsat_cert=True,
        theme="logistics",
    )
    overall = report["summary"]["overall"]
    assert overall["total_trials"] == 160
    assert overall["passed_trials"] == 160
    assert all(trial["passed"] is True for trial in report["trials"])
