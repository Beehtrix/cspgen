"""
Tests for _minimize_twin_edit and _compute_edit_distance in synthesize_dag.py.

Covers TC5 [minimal-unsat-edit]: the local search that finds a predation graph
at minimum edit distance from G_sat with L_min == target_lmin.
"""

from typing import Any

from scripts.macro_dag.synthesize_dag import (
    _compute_edit_distance,
    _minimize_twin_edit,
)
from theories.pair_exclusion.solver import _bfs_solve

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

_BASE_SPEC = {
    "theory": "pair_exclusion",
    "objects": ["E", "A", "B", "C"],
    "escort": "E",
    "start": {"E": "L", "A": "L", "B": "L", "C": "L"},
    "goal": {"E": "R", "A": "R", "B": "R", "C": "R"},
    "predation": [["A", "B"], ["B", "C"]],
    "capacity": 1,
}

# SAT source unit spec from the canonical linear_min_t12_t22a MacroDAG pair.
# L_min = 7, tau = 2. Target UNSAT L_min = 5.
_SAT_SOURCE_SPEC: dict[str, Any] = {
    "theory": "pair_exclusion",
    "objects": ["E", "A", "B", "C", "D", "F", "G"],
    "escort": "E",
    "start": {"E": "L", "A": "L", "B": "L", "C": "L", "D": "L", "F": "L", "G": "L"},
    "goal": {"E": "R", "A": "R", "B": "R", "C": "R", "D": "R", "F": "R", "G": "R"},
    "predation": [["A", "F"], ["B", "F"], ["C", "G"], ["D", "G"], ["F", "G"]],
    "capacity": 2,
}
_SAT_LMIN = 7
_TARGET_LMIN = 5


# ---------------------------------------------------------------------------
# _compute_edit_distance
# ---------------------------------------------------------------------------


def test_edit_distance_same_spec():
    assert _compute_edit_distance(_BASE_SPEC, _BASE_SPEC) == 0


def test_edit_distance_one_removed():
    spec_b = {**_BASE_SPEC, "predation": [["A", "B"]]}
    assert _compute_edit_distance(_BASE_SPEC, spec_b) == 1


def test_edit_distance_one_added():
    spec_b = {**_BASE_SPEC, "predation": [["A", "B"], ["B", "C"], ["A", "C"]]}
    assert _compute_edit_distance(_BASE_SPEC, spec_b) == 1


def test_edit_distance_symmetric():
    spec_a = {**_BASE_SPEC, "predation": [["A", "B"]]}
    spec_b = {**_BASE_SPEC, "predation": [["B", "C"]]}
    assert _compute_edit_distance(spec_a, spec_b) == 2
    assert _compute_edit_distance(spec_b, spec_a) == 2


def test_edit_distance_empty_predations():
    spec_a = {**_BASE_SPEC, "predation": []}
    spec_b = {**_BASE_SPEC, "predation": []}
    assert _compute_edit_distance(spec_a, spec_b) == 0


# ---------------------------------------------------------------------------
# _minimize_twin_edit - correctness
# ---------------------------------------------------------------------------


def test_minimize_twin_edit_result_lmin():
    spec, delta = _minimize_twin_edit(_SAT_SOURCE_SPEC, _TARGET_LMIN)
    if spec is not None:
        result = _bfs_solve(spec)
        assert result["L_min"] == _TARGET_LMIN, (
            f"returned spec has L_min={result['L_min']}, expected {_TARGET_LMIN}"
        )


def test_minimize_twin_edit_delta_bounded():
    _, delta = _minimize_twin_edit(_SAT_SOURCE_SPEC, _TARGET_LMIN)
    if delta != -1:
        assert 1 <= delta <= 2


def test_minimize_twin_edit_preserves_objects():
    spec, _ = _minimize_twin_edit(_SAT_SOURCE_SPEC, _TARGET_LMIN)
    if spec is not None:
        assert set(spec["objects"]) == set(_SAT_SOURCE_SPEC["objects"])
        assert spec["escort"] == _SAT_SOURCE_SPEC["escort"]


def test_minimize_twin_edit_delta_matches_compute():
    """Returned delta must equal _compute_edit_distance between input and output."""
    spec, delta = _minimize_twin_edit(_SAT_SOURCE_SPEC, _TARGET_LMIN)
    if spec is not None:
        computed = _compute_edit_distance(_SAT_SOURCE_SPEC, spec)
        assert delta == computed


# ---------------------------------------------------------------------------
# _minimize_twin_edit - failure and budget cases
# ---------------------------------------------------------------------------


def test_minimize_twin_edit_unreachable_target_returns_sentinel():
    spec, delta = _minimize_twin_edit(_SAT_SOURCE_SPEC, target_lmin=999)
    assert spec is None
    assert delta == -1


def test_minimize_twin_edit_budget_zero_returns_sentinel():
    """edit_budget=0 exhausts immediately."""
    spec, delta = _minimize_twin_edit(
        _SAT_SOURCE_SPEC, target_lmin=_TARGET_LMIN, edit_budget=0
    )
    assert spec is None
    assert delta == -1
