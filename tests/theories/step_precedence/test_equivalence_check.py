"""
Unit tests for StepPrecedenceTheory.equivalence_check.

Equivalence: two specs represent the same partial order iff their transitive
reductions have the same named edge sets. Entity list order does not matter
(set comparison); redundant transitive-closure edges are normalised away.
"""

import copy
from typing import Any

from theories.step_precedence.solver import StepPrecedenceTheory

_THEORY = StepPrecedenceTheory()

_CHAIN: dict[str, Any] = {
    "entities": ["plant_seed", "harvest_grain", "grind_flour"],
    "dependencies": [["plant_seed", "harvest_grain"], ["harvest_grain", "grind_flour"]],
}


# --- accepts -----------------------------------------------------------------

def test_identical_spec():
    assert _THEORY.equivalence_check(_CHAIN, copy.deepcopy(_CHAIN)) is True


def test_entities_list_permuted():
    # Same spec, entities listed in different order
    other = {
        "entities": ["grind_flour", "plant_seed", "harvest_grain"],
        "dependencies": [["plant_seed", "harvest_grain"], ["harvest_grain", "grind_flour"]],
    }
    assert _THEORY.equivalence_check(_CHAIN, other) is True


def test_transitive_closure_added():
    # Original chain plus implied edge plant_seed->grind_flour - same partial order
    with_closure = {
        "entities": list(_CHAIN["entities"]),
        "dependencies": _CHAIN["dependencies"] + [["plant_seed", "grind_flour"]],
    }
    assert _THEORY.equivalence_check(_CHAIN, with_closure) is True


def test_transitive_closure_both_directions():
    # Both sides have extra closure edges - still equivalent
    tc = {
        "entities": list(_CHAIN["entities"]),
        "dependencies": _CHAIN["dependencies"] + [["plant_seed", "grind_flour"]],
    }
    assert _THEORY.equivalence_check(tc, copy.deepcopy(tc)) is True


def test_diamond_with_implied_edges():
    diamond = {
        "entities": ["A", "B", "C", "D"],
        "dependencies": [["A", "B"], ["A", "C"], ["B", "D"], ["C", "D"]],
    }
    with_implied = {
        "entities": ["A", "B", "C", "D"],
        "dependencies": [["A", "B"], ["A", "C"], ["B", "D"], ["C", "D"],
                         ["A", "D"]],  # A->D is implied via A->B->D
    }
    assert _THEORY.equivalence_check(diamond, with_implied) is True


def test_regression_pin_round_trip(regression_spec):
    assert _THEORY.equivalence_check(regression_spec, copy.deepcopy(regression_spec)) is True


# --- rejects -----------------------------------------------------------------

def test_dropped_edge():
    dropped = {
        "entities": list(_CHAIN["entities"]),
        "dependencies": [["plant_seed", "harvest_grain"]],  # harvest_grain->grind_flour missing
    }
    assert _THEORY.equivalence_check(_CHAIN, dropped) is False


def test_reversed_edge():
    reversed_spec = {
        "entities": list(_CHAIN["entities"]),
        "dependencies": [["harvest_grain", "plant_seed"], ["harvest_grain", "grind_flour"]],
    }
    assert _THEORY.equivalence_check(_CHAIN, reversed_spec) is False


def test_different_entity_names():
    renamed = {
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "B"], ["B", "C"]],
    }
    assert _THEORY.equivalence_check(_CHAIN, renamed) is False


def test_different_entity_count():
    shorter = {
        "entities": ["A", "B"],
        "dependencies": [["A", "B"]],
    }
    assert _THEORY.equivalence_check(_CHAIN, shorter) is False


def test_extra_entity():
    extra = {
        "entities": list(_CHAIN["entities"]) + ["extra_step"],
        "dependencies": list(_CHAIN["dependencies"]),
    }
    assert _THEORY.equivalence_check(_CHAIN, extra) is False


# --- malformed input ---------------------------------------------------------

def test_missing_key_returns_false():
    assert _THEORY.equivalence_check({"entities": ["A"]}, {"entities": ["A"]}) is False


def test_both_empty_deps_equal():
    a = {"entities": ["X", "Y", "Z"], "dependencies": []}
    b = {"entities": ["Z", "X", "Y"], "dependencies": []}
    assert _THEORY.equivalence_check(a, b) is True


def test_cyclic_or_invalid_semantics_returns_false_and_diagnoses():
    cyclic = {"entities": ["A", "B"], "dependencies": [["A", "B"], ["B", "A"]]}
    dag = {"entities": ["A", "B"], "dependencies": [["A", "B"]]}
    assert _THEORY.equivalence_check(dag, cyclic) is False
    assert "cycle" in _THEORY.diagnose(dag, cyclic)

    bad_sem = {**_CHAIN, "semantics": {"strict_total_order": False}}
    assert _THEORY.equivalence_check(_CHAIN, bad_sem) is False
    assert "invalid_dependencies" in _THEORY.diagnose(_CHAIN, bad_sem)
    assert _THEORY.equivalence_check("not-a-dict", _CHAIN) is False  # type: ignore[arg-type]
    assert _THEORY.diagnose(_CHAIN, "not-a-dict") == "missing_fields"  # type: ignore[arg-type]
