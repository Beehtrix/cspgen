"""
Unit tests for theories/step_precedence/prefilter.py.

Verifies that prefilter() accepts valid DAGs and rejects cyclic graphs.
Tests use the standalone module-level function; TheoryBase dispatch is
exercised in test_gate_chain.py once solver.py exists.
"""

import pytest

from theories.step_precedence.prefilter import prefilter

# --- fixtures ----------------------------------------------------------------

_CHAIN_3 = {
    "entities": ["plant_seed", "harvest_grain", "grind_flour"],
    "dependencies": [
        ["plant_seed", "harvest_grain"],
        ["harvest_grain", "grind_flour"],
    ],
}

_CYCLE_3 = {
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"], ["C", "A"]],
}


# --- accepts -----------------------------------------------------------------

def test_accepts_regression_pin(regression_spec):
    assert prefilter(regression_spec) is True


def test_accepts_empty_dependencies():
    # antichain - no ordering constraints; trivially a DAG
    spec = {"entities": ["A", "B", "C"], "dependencies": []}
    assert prefilter(spec) is True


def test_accepts_single_entity_no_deps():
    spec = {"entities": ["only_step"], "dependencies": []}
    assert prefilter(spec) is True


def test_accepts_dag_with_isolated_node():
    # D has no edges; A->B->C is a chain; D is isolated - still a DAG
    spec = {
        "entities": ["A", "B", "C", "D"],
        "dependencies": [["A", "B"], ["B", "C"]],
    }
    assert prefilter(spec) is True


def test_accepts_diamond():
    # A->B, A->C, B->D, C->D - classic diamond DAG
    spec = {
        "entities": ["A", "B", "C", "D"],
        "dependencies": [["A", "B"], ["A", "C"], ["B", "D"], ["C", "D"]],
    }
    assert prefilter(spec) is True


def test_accepts_transitive_closure_edges():
    # A->B, B->C, A->C - transitive closure of a chain; still a DAG
    spec = {
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "B"], ["B", "C"], ["A", "C"]],
    }
    assert prefilter(spec) is True


# --- rejects -----------------------------------------------------------------

def test_rejects_direct_cycle_3():
    assert prefilter(_CYCLE_3) is False


def test_rejects_self_loop():
    spec = {"entities": ["A", "B"], "dependencies": [["A", "A"]]}
    assert prefilter(spec) is False


def test_rejects_two_node_cycle():
    spec = {"entities": ["A", "B"], "dependencies": [["A", "B"], ["B", "A"]]}
    assert prefilter(spec) is False


def test_rejects_unsat_twin_of_regression_pin():
    # regression pin + back-edge grind_flour->plant_seed
    twin = {
        "entities": ["plant_seed", "harvest_grain", "grind_flour"],
        "dependencies": [
            ["plant_seed", "harvest_grain"],
            ["harvest_grain", "grind_flour"],
            ["grind_flour", "plant_seed"],
        ],
    }
    assert prefilter(twin) is False


def test_rejects_cycle_embedded_in_larger_dag():
    # A->B->C->A is a cycle; D->A is an extra node - whole graph is cyclic
    spec = {
        "entities": ["A", "B", "C", "D"],
        "dependencies": [["A", "B"], ["B", "C"], ["C", "A"], ["D", "A"]],
    }
    assert prefilter(spec) is False


# --- malformed spec ----------------------------------------------------------

def test_missing_entities_raises():
    with pytest.raises(KeyError, match="entities"):
        prefilter({"dependencies": []})


def test_missing_dependencies_raises():
    with pytest.raises(KeyError, match="dependencies"):
        prefilter({"entities": ["A", "B"]})


def test_unhashable_dependency_endpoint_raises():
    with pytest.raises(ValueError, match="hashable"):
        prefilter({"entities": ["A", "B"], "dependencies": [[{}, "B"]]})


def test_contradictory_semantics_raises():
    with pytest.raises(ValueError, match="semantics"):
        prefilter({
            "entities": ["A", "B"],
            "dependencies": [["A", "B"]],
            "semantics": {"strict_total_order": False},
        })


@pytest.mark.parametrize(
    "override",
    [
        {"target_n": True},
        {"target_N_ord": True},
        {"target_N_ord": [True, 2]},
    ],
)
def test_bool_target_bounds_raise(override):
    with pytest.raises(ValueError):
        prefilter({"entities": ["A", "B"], "dependencies": [["A", "B"]], **override})
