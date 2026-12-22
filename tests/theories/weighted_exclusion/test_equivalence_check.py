"""Unit tests for WeightedExclusionTheory.equivalence_check."""

from __future__ import annotations

import copy
import math
from typing import Any

import pytest

from theories.weighted_exclusion.solver import WeightedExclusionTheory

_THEORY = WeightedExclusionTheory()

_BASE_SPEC: dict[str, Any] = {
    "theory": "weighted_exclusion",
    "entities": ["a", "b", "c", "d"],
    "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
    "weights": {"a": 1.5, "b": 2.0, "c": 1.0, "d": 2.5},
    "budget": 3.0,
}


# ---------------------------------------------------------------------------
# Accepts
# ---------------------------------------------------------------------------


def test_accepts_identical_spec() -> None:
    assert _THEORY.equivalence_check(_BASE_SPEC, copy.deepcopy(_BASE_SPEC)) is True


def test_accepts_reordered_entities_and_conflicts_and_reversed_edges() -> None:
    permuted = {
        "theory": "weighted_exclusion",
        "entities": ["d", "b", "a", "c"],
        "conflicts": [["d", "b"], ["c", "a"], ["b", "c"], ["d", "a"]],
        "weights": {"d": 2.5, "c": 1.0, "b": 2.0, "a": 1.5},
        "budget": 3.0,
    }
    assert _THEORY.equivalence_check(_BASE_SPEC, permuted) is True
    assert _THEORY.equivalence_check(permuted, _BASE_SPEC) is True


def test_accepts_floating_point_within_tolerance() -> None:
    perturbed = copy.deepcopy(_BASE_SPEC)
    perturbed["weights"]["a"] = 1.5 + 1e-10
    perturbed["budget"] = 3.0 - 1e-10
    assert _THEORY.equivalence_check(_BASE_SPEC, perturbed) is True


def test_accepts_zero_budget_empty_conflicts_within_abs_tol() -> None:
    spec1 = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b"],
        "conflicts": [],
        "weights": {"a": 1.0, "b": 2.0},
        "budget": 0.0,
    }
    spec2 = {
        "theory": "weighted_exclusion",
        "entities": ["b", "a"],
        "conflicts": [],
        "weights": {"a": 1.0, "b": 2.0},
        "budget": 1e-10,
    }
    assert _THEORY.equivalence_check(spec1, copy.deepcopy(spec1)) is True
    assert _THEORY.equivalence_check(spec1, spec2) is True


def test_accepts_legacy_without_semantics_vs_explicit_canonical_semantics() -> None:
    explicit = {
        **_BASE_SPEC,
        "semantics": {
            "budget_inclusive": True,
            "conflicts_undirected": True,
            "cover_requirement": "at_least_one_endpoint_per_conflict",
        },
    }
    assert _THEORY.equivalence_check(_BASE_SPEC, explicit) is True
    assert _THEORY.equivalence_check(explicit, _BASE_SPEC) is True


# ---------------------------------------------------------------------------
# Rejects - structural and metric differences
# ---------------------------------------------------------------------------


def test_rejects_floating_point_beyond_tolerance() -> None:
    bad_weight = copy.deepcopy(_BASE_SPEC)
    bad_weight["weights"]["a"] = 1.5 + 1e-6
    assert _THEORY.equivalence_check(_BASE_SPEC, bad_weight) is False

    bad_budget = copy.deepcopy(_BASE_SPEC)
    bad_budget["budget"] = 3.0 + 1e-6
    assert _THEORY.equivalence_check(_BASE_SPEC, bad_budget) is False


def test_rejects_different_entity_set() -> None:
    extra_entity = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c", "d", "e"],
        "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "weights": {"a": 1.5, "b": 2.0, "c": 1.0, "d": 2.5, "e": 1.0},
        "budget": 3.0,
    }
    assert _THEORY.equivalence_check(_BASE_SPEC, extra_entity) is False

    renamed_entity = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c", "x"],
        "conflicts": [["a", "c"], ["a", "x"], ["b", "c"], ["b", "x"]],
        "weights": {"a": 1.5, "b": 2.0, "c": 1.0, "x": 2.5},
        "budget": 3.0,
    }
    assert _THEORY.equivalence_check(_BASE_SPEC, renamed_entity) is False


def test_rejects_different_conflict_graph() -> None:
    fewer_edges = copy.deepcopy(_BASE_SPEC)
    fewer_edges["conflicts"] = [["a", "c"], ["b", "d"]]
    assert _THEORY.equivalence_check(_BASE_SPEC, fewer_edges) is False


def test_rejects_different_weights() -> None:
    diff_weights = copy.deepcopy(_BASE_SPEC)
    diff_weights["weights"]["a"] = 2.5
    assert _THEORY.equivalence_check(_BASE_SPEC, diff_weights) is False


def test_rejects_different_budget() -> None:
    diff_budget = copy.deepcopy(_BASE_SPEC)
    diff_budget["budget"] = 2.0
    assert _THEORY.equivalence_check(_BASE_SPEC, diff_budget) is False


# ---------------------------------------------------------------------------
# Rejects - malformed specs return False without raising
# ---------------------------------------------------------------------------

_MALFORMED_SPECS: list[Any] = [
    None,
    "not_a_dict",
    [],
    {},
    {k: v for k, v in _BASE_SPEC.items() if k != "entities"},
    {k: v for k, v in _BASE_SPEC.items() if k != "conflicts"},
    {k: v for k, v in _BASE_SPEC.items() if k != "weights"},
    {k: v for k, v in _BASE_SPEC.items() if k != "budget"},
    # Non-bipartite triangle
    {
        "entities": ["a", "b", "c"],
        "conflicts": [["a", "b"], ["b", "c"], ["c", "a"]],
        "weights": {"a": 1.0, "b": 1.0, "c": 1.0},
        "budget": 1.0,
    },
    # Bool weight and budget
    {**_BASE_SPEC, "weights": {**_BASE_SPEC["weights"], "a": True}},
    {**_BASE_SPEC, "budget": True},
    {**_BASE_SPEC, "budget": False},
    # Non-finite weight and budget
    {**_BASE_SPEC, "weights": {**_BASE_SPEC["weights"], "a": math.nan}},
    {**_BASE_SPEC, "weights": {**_BASE_SPEC["weights"], "a": math.inf}},
    {**_BASE_SPEC, "budget": math.nan},
    {**_BASE_SPEC, "budget": math.inf},
    # Zero or negative weight / negative budget
    {**_BASE_SPEC, "weights": {**_BASE_SPEC["weights"], "a": 0.0}},
    {**_BASE_SPEC, "weights": {**_BASE_SPEC["weights"], "a": -1.0}},
    {**_BASE_SPEC, "budget": -1.0},
    # Unhashable entities and conflict endpoints
    {**_BASE_SPEC, "entities": [["a"], "b", "c", "d"]},
    {**_BASE_SPEC, "conflicts": [[{}, "c"]]},
    # Duplicate conflicts (exact and mirror) and self-loop
    {**_BASE_SPEC, "conflicts": [["a", "c"], ["a", "c"]]},
    {**_BASE_SPEC, "conflicts": [["a", "c"], ["c", "a"]]},
    {**_BASE_SPEC, "conflicts": [["a", "a"]]},
    # Invalid semantics
    {**_BASE_SPEC, "semantics": None},
    {**_BASE_SPEC, "semantics": {"unknown_rule": True}},
    {**_BASE_SPEC, "semantics": {"budget_inclusive": False}},
    {**_BASE_SPEC, "semantics": {"budget_inclusive": 1}},
    {**_BASE_SPEC, "semantics": {"conflicts_undirected": False}},
    {**_BASE_SPEC, "semantics": {"cover_requirement": "both_endpoints"}},
]


@pytest.mark.parametrize("malformed", _MALFORMED_SPECS)
def test_malformed_spec_returns_false_without_raising(malformed: Any) -> None:
    assert _THEORY.equivalence_check(malformed, _BASE_SPEC) is False
    assert _THEORY.equivalence_check(_BASE_SPEC, malformed) is False
    assert _THEORY.equivalence_check(malformed, malformed) is False
