"""
R7 [boundary-validation] - Relational Integrity at System Boundaries.

Three invariant classes tested here:

Check ordering on untrusted sequences - membership checks must run before
set() to avoid crashing on unhashable elements.

Bool/int subclass trap - bool is a subclass of int in Python; isinstance(True, int)
is True. Numeric spec parameters (capacity, deadline, duration) must explicitly
exclude booleans or True/False will silently pass as 1/0.

Relational integrity - endpoints of relations (predation pairs, dependency edges)
must belong to the declared entity/object set. Mapping fields (start, goal) must
cover the declared set bidirectionally. Missing or phantom references must be
caught at the spec boundary, not surfaced as a KeyError crash downstream.

See docs/guides/code_audit_criteria.md R7 [boundary-validation].
"""

import pytest
from pydantic import ValidationError

from theories.critical_path_scheduling.certifying_verifier import (
    _validate_spec as critical_path_scheduling_certifying_validate_spec,
)
from theories.critical_path_scheduling.certifying_verifier import (
    verify_unsat_path,
)
from theories.critical_path_scheduling.solver import CriticalPathTheory
from theories.critical_path_scheduling.solver_bf import (
    solve_bf as critical_path_scheduling_solve_bf,
)
from theories.critical_path_scheduling.solver_z3 import (
    solve_z3 as critical_path_scheduling_solve_z3,
)
from theories.critical_path_scheduling.spec_models import CriticalPathSchedulingSpec
from theories.critical_path_scheduling.verifier import (
    _validate_spec as critical_path_scheduling_verifier_validate_spec,
)
from theories.pair_exclusion.solver import PairExclusionTheory
from theories.pair_exclusion.solver_asp import solve_asp as pair_exclusion_solve_asp
from theories.pair_exclusion.solver_nx import solve_nx as pair_exclusion_solve_nx
from theories.pair_exclusion.spec_models import CertifiedPuzzleSpec, PairExclusionSpec
from theories.pair_exclusion.verifier import (
    _validate_spec as pair_exclusion_validate_spec,
)
from theories.step_precedence.prefilter import prefilter as step_precedence_prefilter
from theories.step_precedence.solver import StepPrecedenceTheory
from theories.step_precedence.solver_graphlib import (
    solve_graphlib as step_precedence_solve_graphlib,
)
from theories.step_precedence.spec_models import (
    CertifiedStepPrecedenceSpec,
    StepPrecedenceSpec,
)
from theories.step_precedence.verifier import (
    _validate_spec as step_precedence_validate_spec,
)
from theories.weighted_exclusion.solver import WeightedExclusionTheory
from theories.weighted_exclusion.solver_bf import (
    solve_bf as weighted_exclusion_solve_bf,
)
from theories.weighted_exclusion.spec_models import WeightedExclusionSpec
from theories.weighted_exclusion.verifier import (
    _validate_spec as weighted_exclusion_validate_spec,
)

# ---------------------------------------------------------------------------
# Inline spec fixtures
# ---------------------------------------------------------------------------

_CRITICAL_PATH_SCHEDULING_SPEC_UNSAT = {
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"]],
    "durations": {"A": 3, "B": 4, "C": 2},
    "deadline": 8,
}

_PAIR_EXCLUSION_WGC = {
    "objects": ["wolf", "goat", "cabbage", "escort"],
    "escort": "escort",
    "capacity": 1,
    "start": {"wolf": "L", "goat": "L", "cabbage": "L", "escort": "L"},
    "goal":  {"wolf": "R", "goat": "R", "cabbage": "R", "escort": "R"},
    "predation": [["wolf", "goat"], ["goat", "cabbage"]],
}

_critical_path_theory = CriticalPathTheory()
_pair_exclusion_theory = PairExclusionTheory()
_step_precedence_theory = StepPrecedenceTheory()
_weighted_exclusion_theory = WeightedExclusionTheory()

_WEIGHTED_EXCLUSION_BASE = {
    "theory": "weighted_exclusion",
    "entities": ["a", "b"],
    "conflicts": [["a", "b"]],
    "weights": {"a": 1.0, "b": 1.0},
    "budget": 1.0,
}


# ===========================================================================
# Check ordering: unhashable element must not crash via set()
# ===========================================================================

def test_path_unhashable_inner_list_returns_dict_not_raises():
    # [["A","B"], "B", "C"] - ["A","B"] is unhashable; if set(path) ran first
    # it would raise TypeError instead of returning a structured dict.
    result = verify_unsat_path([["A", "B"], "B", "C"], _CRITICAL_PATH_SCHEDULING_SPEC_UNSAT)  # type: ignore[list-item]
    assert isinstance(result, dict)
    assert result["valid"] is False
    assert "not in spec entities" in result["violation"]


def test_path_unhashable_dict_element_returns_dict_not_raises():
    result = verify_unsat_path([{"key": "A"}, "B", "C"], _CRITICAL_PATH_SCHEDULING_SPEC_UNSAT)  # type: ignore[list-item]
    assert isinstance(result, dict)
    assert result["valid"] is False
    assert "not in spec entities" in result["violation"]


# ===========================================================================
# Bool/int subclass trap at spec boundary
# ===========================================================================

def test_pair_exclusion_capacity_bool_true_rejected():
    bad = {**_PAIR_EXCLUSION_WGC, "capacity": True}
    with pytest.raises(ValueError, match="capacity"):
        pair_exclusion_validate_spec(bad)


def test_pair_exclusion_capacity_bool_false_rejected():
    bad = {**_PAIR_EXCLUSION_WGC, "capacity": False}
    with pytest.raises(ValueError, match="capacity"):
        pair_exclusion_validate_spec(bad)


def test_critical_path_scheduling_bool_deadline_rejected():
    with pytest.raises(ValueError, match="deadline"):
        critical_path_scheduling_certifying_validate_spec({
            "entities": ["A"], "durations": {"A": 1}, "deadline": True
        })


def test_critical_path_scheduling_bool_duration_rejected():
    with pytest.raises(ValueError, match="duration"):
        critical_path_scheduling_certifying_validate_spec({
            "entities": ["A"], "durations": {"A": True}, "deadline": 5
        })


# ===========================================================================
# Relational integrity at spec boundary
# ===========================================================================

def test_pair_exclusion_predation_references_unknown_object():
    bad = {**_PAIR_EXCLUSION_WGC, "predation": [["wolf", "UNKNOWN"]]}
    with pytest.raises(ValueError, match="references object not in"):
        pair_exclusion_validate_spec(bad)


def test_pair_exclusion_predation_mirror_duplicate_rejected():
    # ["wolf", "goat"] and ["goat", "wolf"] are the same undirected pair; frozenset dedup must fire
    bad = {
        **_PAIR_EXCLUSION_WGC,
        "predation": [["wolf", "goat"], ["goat", "wolf"]],
    }
    with pytest.raises(ValidationError, match="duplicate predation pair"):
        PairExclusionSpec.model_validate(bad)


def test_pair_exclusion_start_mapping_missing_object():
    bad = dict(_PAIR_EXCLUSION_WGC)
    bad["start"] = {"wolf": "L", "goat": "L", "escort": "L"}  # cabbage absent
    with pytest.raises(ValueError, match="missing objects"):
        pair_exclusion_validate_spec(bad)


def test_pair_exclusion_goal_mapping_extra_phantom_object():
    bad = dict(_PAIR_EXCLUSION_WGC)
    bad["goal"] = {**_PAIR_EXCLUSION_WGC["goal"], "phantom": "R"}
    with pytest.raises(ValueError, match="unknown objects"):
        pair_exclusion_validate_spec(bad)


def test_critical_path_scheduling_durations_missing_entity():
    with pytest.raises(ValueError, match="missing entities"):
        critical_path_scheduling_certifying_validate_spec({
            "entities": ["A", "B"],
            "durations": {"A": 1},  # B absent - domain coverage violation
            "deadline": 5,
        })


def test_critical_path_scheduling_dependency_references_unknown_entity():
    with pytest.raises(ValueError, match="unknown entity"):
        critical_path_scheduling_certifying_validate_spec({
            "entities": ["A", "B"],
            "durations": {"A": 1, "B": 1},
            "deadline": 5,
            "dependencies": [["A", "GHOST"]],
        })


def test_step_precedence_dependency_references_unknown_entity():
    with pytest.raises(ValueError, match="references entity not in 'entities'"):
        step_precedence_validate_spec({
            "entities": ["A", "B"],
            "dependencies": [["A", "GHOST"]],
        })


def test_step_precedence_entities_duplicate_rejected():
    with pytest.raises(ValueError, match="duplicate entries"):
        step_precedence_validate_spec({
            "entities": ["A", "A", "B"],
            "dependencies": [["A", "B"]],
        })


# ===========================================================================
# Dependency endpoint hashability (verifier._validate_spec - has the guard)
# ===========================================================================

@pytest.mark.parametrize("bad_dep", [
    [{}, "B"],
    ["A", []],
    [{"nested": 1}, {"nested": 2}],
])
def test_dependency_unhashable_endpoint_raises_value_error(bad_dep):
    with pytest.raises(ValueError, match="hashable"):
        critical_path_scheduling_verifier_validate_spec({
            "entities": ["A", "B"],
            "durations": {"A": 1, "B": 1},
            "deadline": 5,
            "dependencies": [bad_dep],
        })


# ===========================================================================
# Dependency endpoint hashability (solver._validate_spec_schema - critical_path_scheduling only)
# ===========================================================================

@pytest.mark.parametrize("bad_endpoint", [{}, []])
def test_critical_path_scheduling_solver_dependency_unhashable_endpoint_raises_value_error(bad_endpoint):
    with pytest.raises(ValueError, match="hashable"):
        _critical_path_theory.solve({
            "entities": ["A", "B"],
            "dependencies": [[bad_endpoint, "B"]],
            "durations": {"A": 1, "B": 1},
            "deadline": 5,
        })


# ===========================================================================
# Cross-theory: unhashable relation endpoints must raise ValueError (not TypeError)
# R7 [boundary-validation] - all theories must guard before set membership test
# ===========================================================================

@pytest.mark.parametrize("validate_fn,bad_spec", [
    (
        pair_exclusion_validate_spec,
        {
            "objects": ["A", "B"], "escort": "A", "capacity": 1,
            "start": {"A": "L", "B": "L"}, "goal": {"A": "R", "B": "R"},
            "predation": [[{}, "B"]],
        },
    ),
    (
        step_precedence_validate_spec,
        {
            "entities": ["A", "B"],
            "dependencies": [[{}, "B"]],
        },
    ),
    (
        critical_path_scheduling_verifier_validate_spec,
        {
            "entities": ["A", "B"],
            "durations": {"A": 1, "B": 1},
            "deadline": 5,
            "dependencies": [[{}, "B"]],
        },
    ),
    (
        critical_path_scheduling_solve_bf,
        {
            "entities": ["A", "B"],
            "durations": {"A": 1, "B": 1},
            "deadline": 1,
            "dependencies": [[{}, "B"]],
        },
    ),
    (
        critical_path_scheduling_solve_z3,
        {
            "entities": ["A", "B"],
            "durations": {"A": 1, "B": 1},
            "deadline": 1,
            "dependencies": [[{}, "B"]],
        },
    ),
    (
        step_precedence_solve_graphlib,
        {
            "entities": ["A", "B"],
            "dependencies": [[{}, "B"]],
        },
    ),
    (
        pair_exclusion_solve_nx,
        {
            "objects": ["A", "B"], "escort": "A", "capacity": 1,
            "start": {"A": "L", "B": "L"}, "goal": {"A": "R", "B": "R"},
            "predation": [[{}, "B"]],
        },
    ),
    (
        pair_exclusion_solve_asp,
        {
            "objects": ["A", "B"], "escort": "A", "capacity": 1,
            "start": {"A": "L", "B": "L"}, "goal": {"A": "R", "B": "R"},
            "predation": [[{}, "B"]],
        },
    ),
    (
        _pair_exclusion_theory.solve,
        {
            "objects": ["A", "B"], "escort": "A", "capacity": 1,
            "start": {"A": "L", "B": "L"}, "goal": {"A": "R", "B": "R"},
            "predation": [[{}, "B"]],
        },
    ),
    (
        _step_precedence_theory.solve,
        {
            "entities": ["A", "B"],
            "dependencies": [[{}, "B"]],
        },
    ),
    (
        _critical_path_theory.solve,
        {
            "entities": ["A", "B"],
            "dependencies": [[{}, "B"]],
            "durations": {"A": 1, "B": 1},
            "deadline": 5,
        },
    ),
    (
        weighted_exclusion_validate_spec,
        {
            "entities": ["A", "B"],
            "conflicts": [[{}, "B"]],
            "weights": {"A": 1.0, "B": 1.0},
            "budget": 1.0,
        },
    ),
    (
        weighted_exclusion_solve_bf,
        {
            "entities": ["A", "B"],
            "conflicts": [[{}, "B"]],
            "weights": {"A": 1.0, "B": 1.0},
            "budget": 1.0,
        },
    ),
    (
        _weighted_exclusion_theory.solve,
        {
            "entities": ["A", "B"],
            "conflicts": [[{}, "B"]],
            "weights": {"A": 1.0, "B": 1.0},
            "budget": 1.0,
        },
    ),
])
def test_relation_unhashable_endpoint_raises_value_error(validate_fn, bad_spec):
    with pytest.raises(ValueError, match="hashable"):
        validate_fn(bad_spec)


# ===========================================================================
# Cross-theory: unhashable entity/object identifiers must raise ValueError
# R7 [boundary-validation] - set(entities/objects) must be guarded before use
# ===========================================================================

@pytest.mark.parametrize("validate_fn,bad_spec", [
    (
        pair_exclusion_validate_spec,
        {
            "objects": [["A", "B"], "C"], "escort": "C", "capacity": 1,
            "start": {"C": "L"}, "goal": {"C": "R"}, "predation": [],
        },
    ),
    (
        step_precedence_prefilter,
        {
            "entities": [["A", "B"], "C"],
            "dependencies": [],
        },
    ),
    (
        step_precedence_validate_spec,
        {
            "entities": [["A", "B"], "C"],
            "dependencies": [],
        },
    ),
    (
        critical_path_scheduling_verifier_validate_spec,
        {
            "entities": [["A", "B"], "C"],
            "durations": {"C": 1},
            "deadline": 1,
            "dependencies": [],
        },
    ),
    (
        critical_path_scheduling_solve_bf,
        {
            "entities": [["A", "B"], "C"],
            "durations": {"C": 1},
            "deadline": 1,
        },
    ),
    (
        critical_path_scheduling_solve_z3,
        {
            "entities": [["A", "B"], "C"],
            "durations": {"C": 1},
            "deadline": 1,
            "dependencies": [],
        },
    ),
    (
        step_precedence_solve_graphlib,
        {
            "entities": [["A", "B"], "C"],
            "dependencies": [],
        },
    ),
    (
        pair_exclusion_solve_nx,
        {
            "objects": [["A", "B"], "C"], "escort": "C", "capacity": 1,
            "start": {"C": "L"}, "goal": {"C": "R"}, "predation": [],
        },
    ),
    (
        pair_exclusion_solve_asp,
        {
            "objects": [["A", "B"], "C"], "escort": "C", "capacity": 1,
            "start": {"C": "L"}, "goal": {"C": "R"}, "predation": [],
        },
    ),
    (
        _pair_exclusion_theory.solve,
        {
            "objects": [["A", "B"], "C"], "escort": "C", "capacity": 1,
            "start": {"C": "L"}, "goal": {"C": "R"}, "predation": [],
        },
    ),
    (
        _step_precedence_theory.solve,
        {
            "entities": [["A", "B"], "C"],
            "dependencies": [],
        },
    ),
    (
        _critical_path_theory.solve,
        {
            "entities": [["A", "B"], "C"],
            "durations": {"C": 1},
            "deadline": 1,
            "dependencies": [],
        },
    ),
    (
        weighted_exclusion_validate_spec,
        {
            "entities": [["A", "B"], "C"],
            "conflicts": [],
            "weights": {"C": 1.0},
            "budget": 1.0,
        },
    ),
    (
        weighted_exclusion_solve_bf,
        {
            "entities": [["A", "B"], "C"],
            "conflicts": [],
            "weights": {"C": 1.0},
            "budget": 1.0,
        },
    ),
    (
        _weighted_exclusion_theory.solve,
        {
            "entities": [["A", "B"], "C"],
            "conflicts": [],
            "weights": {"C": 1.0},
            "budget": 1.0,
        },
    ),
])
def test_entity_container_unhashable_raises_value_error(validate_fn, bad_spec):
    with pytest.raises(ValueError, match="hashable"):
        validate_fn(bad_spec)


# ===========================================================================
# Numeric field bool/string rejection - critical_path_length and unsat_twin.deadline
# (deadline and durations are covered by existing tests above; included here
# for completeness and to cover string inputs which the existing tests omit)
# ===========================================================================

@pytest.mark.parametrize("base_override", [
    {"deadline": True},
    {"deadline": "10"},
    {"durations": {"A": True, "B": 1}},
    {"durations": {"A": "3", "B": 1}},
    {"critical_path_length": True},
    {"critical_path_length": "9"},
    {"unsat_twin": {"deadline": True}},
    {"unsat_twin": {"deadline": "8"}},
])
def test_numeric_fields_reject_booleans_and_strings(base_override):
    base = {"entities": ["A", "B"], "durations": {"A": 1, "B": 1}, "deadline": 5}
    base.update(base_override)
    with pytest.raises(ValueError):
        critical_path_scheduling_verifier_validate_spec(base)


# ===========================================================================
# Cross-theory: Certified*Spec union fields reject bool at model ingress
# R7 [boundary-validation] - mode="before" field/model validators must fire
# before Pydantic coerces bool -> int for union-typed numeric fields
# ===========================================================================

_STEP_PRECEDENCE_CERTIFIED_BASE = {
    "theory": "step_precedence",
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"]],
    "N_ord": 1,
    "Order": ["A", "B", "C"],
    "longest_path_hops": 2,
    "sat_certificate": "SAT",
    "unsat_certificate": None,
    "sat": True,
    "twin_path": None,
}

_PAIR_EXCLUSION_CERTIFIED_BASE = {
    "theory": "pair_exclusion",
    "objects": ["E", "A", "B"],
    "escort": "E",
    "start": {"E": "L", "A": "L", "B": "L"},
    "goal":  {"E": "R", "A": "R", "B": "R"},
    "predation": [["A", "B"]],
    "capacity": 1,
    "tau": 1,
    "L_min": 3,
    "N_paths": 2,
    "sat_certificate": "SAT",
    "witness": [
        {"step": 1, "cargo": ["A"], "dir": "L->R"},
        {"step": 2, "cargo": [],    "dir": "R->L"},
        {"step": 3, "cargo": ["B"], "dir": "L->R"},
    ],
    "puzzle_grade": {
        "tier": "A", "score": 50, "n_backtracking_steps": 0,
        "unique_solution": False, "rejection_reasons": [],
    },
    "optimality_certificate": {
        "type": "computational", "solver": "Z3_BMC",
        "depth_checked": 2, "proven_lower_bound": 3, "claim": "depth 2 exhausted",
    },
    "solvable_at_tau": True,
    "sat": True,
    "unsat_certificate": {
        "type": "structural", "theorem": "Koenig",
        "capacity": 0, "tau": 1, "matching": [["A", "B"]],
        "proof": "Maximum matching {A,B} has size 1; tau=1; capacity 0 < tau = unsolvable.",
        "argument": "3-object ferry with one predation pair is structurally UNSAT at capacity 0.",
    },
}


@pytest.mark.parametrize("model_cls,base_fixture,field", [
    (CertifiedStepPrecedenceSpec, _STEP_PRECEDENCE_CERTIFIED_BASE, "N_ord"),
    (CertifiedStepPrecedenceSpec, _STEP_PRECEDENCE_CERTIFIED_BASE, "n"),
    (CertifiedPuzzleSpec, _PAIR_EXCLUSION_CERTIFIED_BASE, "n"),
    (CertifiedPuzzleSpec, _PAIR_EXCLUSION_CERTIFIED_BASE, "alcuin"),
])
def test_cross_theory_union_fields_reject_bool_at_ingress(model_cls, base_fixture, field):
    with pytest.raises(ValidationError, match=r"not bool"):
        model_cls.model_validate({**base_fixture, field: True})


# ===========================================================================
# Relational edge arity validation - under-arity and over-arity
# R7 [boundary-validation] - 1-element and 3-element edges must not reach
# downstream code as a bare Python unpack crash
# ===========================================================================

@pytest.mark.parametrize("model_cls,spec,expected_match", [
    # pair_exclusion - under-arity: predation edge with 1 vertex
    (
        PairExclusionSpec,
        {**_PAIR_EXCLUSION_WGC, "predation": [["wolf"]]},
        r"\b2\b",
    ),
    # pair_exclusion - over-arity: predation edge with 3 vertices
    (
        PairExclusionSpec,
        {**_PAIR_EXCLUSION_WGC, "predation": [["wolf", "goat", "cabbage"]]},
        r"\b2\b",
    ),
    # step_precedence - under-arity: dependency edge with 1 entity
    (
        StepPrecedenceSpec,
        {"theory": "step_precedence", "entities": ["A", "B"], "dependencies": [["A"]]},
        "2-element",
    ),
    # step_precedence - over-arity: dependency edge with 3 entities
    (
        StepPrecedenceSpec,
        {"theory": "step_precedence", "entities": ["A", "B", "C"], "dependencies": [["A", "B", "C"]]},
        "2-element",
    ),
    # critical_path_scheduling - under-arity: dependency edge with 1 entity
    (
        CriticalPathSchedulingSpec,
        {
            "theory": "critical_path_scheduling",
            "entities": ["A", "B"],
            "durations": {"A": 1, "B": 1},
            "deadline": 2,
            "dependencies": [["A"]],
        },
        "2-element",
    ),
    # critical_path_scheduling - over-arity: dependency edge with 3 entities
    (
        CriticalPathSchedulingSpec,
        {
            "theory": "critical_path_scheduling",
            "entities": ["A", "B", "C"],
            "durations": {"A": 1, "B": 1, "C": 1},
            "deadline": 3,
            "dependencies": [["A", "B", "C"]],
        },
        "2-element",
    ),
    # weighted_exclusion - under-arity: conflict edge with 1 entity
    (
        WeightedExclusionSpec,
        {
            "theory": "weighted_exclusion",
            "entities": ["A", "B"],
            "weights": {"A": 1.0, "B": 1.0},
            "budget": 1.0,
            "conflicts": [["A"]],
        },
        "2-element",
    ),
    # weighted_exclusion - over-arity: conflict edge with 3 entities
    (
        WeightedExclusionSpec,
        {
            "theory": "weighted_exclusion",
            "entities": ["A", "B", "C"],
            "weights": {"A": 1.0, "B": 1.0, "C": 1.0},
            "budget": 1.0,
            "conflicts": [["A", "B", "C"]],
        },
        "2-element",
    ),
])
def test_relational_edge_arity_violation_raises(model_cls, spec, expected_match):
    with pytest.raises(ValidationError, match=expected_match):
        model_cls.model_validate(spec)


# ===========================================================================
# critical_path_scheduling certifying validator: surplus durations key referencing unknown entity
# R7 [boundary-validation] - durations dict must not contain keys outside entities
# ===========================================================================

def test_critical_path_scheduling_durations_extra_phantom_entity_rejected():
    with pytest.raises(ValueError, match="unknown entities"):
        critical_path_scheduling_certifying_validate_spec({
            "entities": ["A", "B"],
            "durations": {"A": 1, "B": 1, "PHANTOM": 1},
            "deadline": 5,
        })


# ===========================================================================
# step_precedence: CertifiedStepPrecedenceSpec unsat_twin entity/dependency
# order must not affect acceptance (set semantics throughout)
# ===========================================================================

def test_step_precedence_twin_collection_order_invariance():
    twin = {
        "theory": "step_precedence",
        "entities": ["C", "B", "A"],
        "dependencies": [["B", "A"], ["A", "B"]],
    }
    CertifiedStepPrecedenceSpec.model_validate(
        {**_STEP_PRECEDENCE_CERTIFIED_BASE, "unsat_twin": twin}
    )


# ===========================================================================
# weighted_exclusion: R7 [boundary-validation]
# ===========================================================================


@pytest.mark.parametrize("bad_bool", [True, False])
def test_weighted_exclusion_bool_budget_and_weights_rejected(bad_bool):
    with pytest.raises(ValueError, match="budget"):
        weighted_exclusion_validate_spec({**_WEIGHTED_EXCLUSION_BASE, "budget": bad_bool})
    with pytest.raises(ValueError, match="weight"):
        weighted_exclusion_validate_spec(
            {**_WEIGHTED_EXCLUSION_BASE, "weights": {"a": bad_bool, "b": 1.0}}
        )


def test_weighted_exclusion_unknown_conflict_endpoint_rejected():
    with pytest.raises(ValueError, match="unknown entity"):
        weighted_exclusion_validate_spec(
            {**_WEIGHTED_EXCLUSION_BASE, "conflicts": [["a", "ghost"]]}
        )


def test_weighted_exclusion_missing_and_extra_weight_keys_rejected():
    with pytest.raises(ValueError, match="missing from 'weights'"):
        weighted_exclusion_validate_spec(
            {**_WEIGHTED_EXCLUSION_BASE, "weights": {"a": 1.0}}
        )
    with pytest.raises(ValueError, match="keys not in entities"):
        weighted_exclusion_validate_spec(
            {**_WEIGHTED_EXCLUSION_BASE, "weights": {"a": 1.0, "b": 1.0, "phantom": 1.0}}
        )


def test_weighted_exclusion_mirror_duplicate_conflict_rejected():
    bad = {**_WEIGHTED_EXCLUSION_BASE, "conflicts": [["a", "b"], ["b", "a"]]}
    with pytest.raises(ValueError, match="duplicate conflict"):
        weighted_exclusion_validate_spec(bad)
    with pytest.raises(ValueError, match="duplicate conflict"):
        weighted_exclusion_solve_bf(bad)
    with pytest.raises(ValueError, match="duplicate conflict"):
        _weighted_exclusion_theory.solve(bad)
    with pytest.raises(ValidationError, match="duplicate conflict"):
        WeightedExclusionSpec.model_validate(bad)
