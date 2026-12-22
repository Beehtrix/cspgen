"""
P5 [candidate-contract] - Candidate vs. Spec Contract Duality.

Pattern 2 certifying functions accept untrusted candidate data from agents,
solvers, or evaluation harnesses. They must return a structured
{"valid": False, "violation": ...} dict on ANY malformed input - they must
never raise an unhandled exception regardless of candidate shape or content.

Spec corruption (KeyError / ValueError) is the orthogonal case and is tested
in test_relational_integrity.py.

See docs/guides/code_audit_criteria.md P5 [candidate-contract].
"""

import pytest

from theories.binary_clause_logic.certifying_verifier import (
    verify_candidate as binary_clause_logic_verify_candidate,
)
from theories.bipartite_vertex_cover.certifying_verifier import (
    verify_candidate as bipartite_vertex_cover_verify_candidate,
)
from theories.critical_path_scheduling.certifying_verifier import (
    verify_candidate as critical_path_scheduling_verify_candidate,
)
from theories.critical_path_scheduling.certifying_verifier import (
    verify_schedule,
    verify_unsat_path,
)
from theories.critical_path_scheduling.verifier import _check_ordering, _check_sat_cert
from theories.parallel_workflow_cover.certifying_verifier import (
    verify_candidate as parallel_workflow_cover_verify_candidate,
)
from theories.temporal_clause_logic.certifying_verifier import (
    verify_candidate as temporal_clause_logic_verify_candidate,
)
from theories.weighted_exclusion.certifying_verifier import (
    verify_candidate as weighted_exclusion_verify_candidate,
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

_CRITICAL_PATH_SCHEDULING_SPEC_SAT = {
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"]],
    "durations": {"A": 3, "B": 4, "C": 2},
    "deadline": 9,
}


# ===========================================================================
# verify_unsat_path - never raises on malformed candidate
# ===========================================================================

@pytest.mark.parametrize("bad_path", [
    None,
    42,
    [],                            # empty list candidate
    {},
    "not_a_list",
    [["A", "B"], "C"],          # inner list is unhashable - triggers TypeError guard
    [{"key": "A"}, "B"],        # dict element
    [None, "B", "C"],           # None element
    [True, "B", "C"],           # bool element (True not in entity set)
    [1, 2, 3],                  # ints, none in entity set
])
def test_verify_unsat_path_never_raises(bad_path):
    result = verify_unsat_path(bad_path, _CRITICAL_PATH_SCHEDULING_SPEC_UNSAT)
    assert isinstance(result, dict), (
        f"verify_unsat_path raised or returned non-dict for {bad_path!r}"
    )
    assert "valid" in result
    assert result["valid"] is False


# ===========================================================================
# verify_schedule - never raises on malformed candidate
# ===========================================================================

@pytest.mark.parametrize("bad_schedule", [
    None,
    {},                                          # empty dict candidate
    {"A": 0},                                    # incomplete coverage (missing B, C)
    "not_a_dict",
    [0, 3, 7],
    {"A": [1], "B": 3, "C": 7},             # list as start time
    {"A": True, "B": 3, "C": 7},            # bool as start time
    {"A": "zero", "B": 3, "C": 7},          # string as start time
    {"A": None, "B": 3, "C": 7},            # None as start time
    {"A": {"nested": 0}, "B": 3, "C": 7},  # dict as start time
])
def test_verify_schedule_never_raises(bad_schedule):
    result = verify_schedule(bad_schedule, _CRITICAL_PATH_SCHEDULING_SPEC_SAT)
    assert isinstance(result, dict), (
        f"verify_schedule raised or returned non-dict for {bad_schedule!r}"
    )
    assert "valid" in result
    assert result["valid"] is False


# ===========================================================================
# _check_ordering - bijection guard prevents KeyError on partial candidates
# ===========================================================================

@pytest.mark.parametrize("bad_ordering", [
    ["A", "B"],       # missing C - pos dict won't have C, but guard fires first
    ["A", "B", "D"],  # D not in entity_set, C absent
    [],               # empty
])
def test_ordering_candidate_omitting_entities_never_raises_key_error(bad_ordering):
    entity_set = {"A", "B", "C"}
    edge_set = {("A", "B"), ("B", "C")}
    spec = {"Order": bad_ordering}
    result, msg = _check_ordering(spec, entity_set, edge_set, require_cert=False)
    assert result is False
    assert "bijection" in msg


# ===========================================================================
# _check_sat_cert - bool guard fires before == check
# ===========================================================================

def test_candidate_scalar_metrics_reject_booleans():
    # stored_critical_path_length=1: True == 1 in Python - without the bool guard the value check
    # would evaluate True != 1 = False and silently pass.
    spec = {
        "sat_certificate": {
            "schedule": {"A": 0, "B": 3, "C": 7},
            "makespan": True,
        }
    }
    entity_set = {"A", "B", "C"}
    edge_set = {("A", "B"), ("B", "C")}
    durations = {"A": 3, "B": 4, "C": 2}
    result, msg = _check_sat_cert(
        spec, entity_set, edge_set, durations, deadline=9, stored_critical_path_length=1, require_cert=False
    )
    assert result is False
    assert "must be an integer" in msg
    assert "True != 1" not in msg


# ===========================================================================
# weighted_exclusion: verify_candidate never raises on malformed inputs (P5 [candidate-contract])
# ===========================================================================

_WEIGHTED_EXCLUSION_VALID_SAT = {
    "entities": ["a", "b"],
    "conflicts": [["a", "b"]],
    "weights": {"a": 1.0, "b": 2.0},
    "budget": 1.0,
    "sat": True,
    "bipartition": [["a"], ["b"]],
    "cut_weight": 1.0,
    "cover": ["a"],
    "flow_dict": {"a": {"b": 1.0}, "b": {}},
}

_WEIGHTED_EXCLUSION_VALID_UNSAT = {
    "entities": ["a", "b"],
    "conflicts": [["a", "b"]],
    "weights": {"a": 2.0, "b": 2.0},
    "budget": 1.0,
    "sat": False,
    "bipartition": [["a"], ["b"]],
    "cut_weight": 2.0,
    "cut_partition": [[], ["a", "b"]],
    "flow_dict": {"a": {"b": 2.0}, "b": {}},
}


@pytest.mark.parametrize(
    "bad_candidate",
    [
        None,
        42,
        "not_a_dict",
        [],
        {},
        # Unhashable elements in entities
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "entities": [["a"], "b"]},
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "entities": [{"a": 1}, "b"]},
        # Unhashable elements in conflicts
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "conflicts": [[{}, "b"]]},
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "conflicts": [["a", ["b"]]]},
        # Unhashable / malformed bipartition
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "bipartition": [[["a"]], ["b"]]},
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "bipartition": [[{"a": 1}], ["b"]]},
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "bipartition": ["a", "b"]},
        # Unhashable / malformed cover
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "cover": [["a"]]},
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "cover": [{"a": 1}]},
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "cover": None},
        # Unhashable / malformed cut_partition on UNSAT
        {**_WEIGHTED_EXCLUSION_VALID_UNSAT, "cut_partition": [[], [["a"], "b"]]},
        {**_WEIGHTED_EXCLUSION_VALID_UNSAT, "cut_partition": [[{"a": 1}], ["b"]]},
        {**_WEIGHTED_EXCLUSION_VALID_UNSAT, "cut_partition": None},
        # Malformed flow_dict
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "flow_dict": None},
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "flow_dict": ["not_a_dict"]},
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "flow_dict": {"a": "not_a_dict"}},
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "flow_dict": {"a": {"b": [1.0]}}},
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "flow_dict": {"a": {"b": True}}},
        # Bool metrics
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "cut_weight": True},
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "budget": True},
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "weights": {"a": True, "b": 2.0}},
        {**_WEIGHTED_EXCLUSION_VALID_SAT, "sat": 1},
    ],
)
def test_weighted_exclusion_verify_candidate_never_raises(bad_candidate):
    ok, reason = weighted_exclusion_verify_candidate(bad_candidate)
    assert ok is False
    assert isinstance(reason, str) and len(reason) > 0


# ===========================================================================
# bipartite_vertex_cover: verify_candidate never raises on malformed inputs (P5 [candidate-contract])
# ===========================================================================

_BIPARTITE_VERTEX_COVER_VALID_SAT = {
    "vertices": ["a", "b"],
    "edges": [["a", "b"]],
    "k": 1,
    "tau": 1,
    "sat": True,
    "Vertex_cover": ["a"],
    "sat_certificate": {
        "type": "vertex_cover",
        "cover": ["a"],
        "proof": "Cover ['a'] covers edge [a, b].",
    },
}

_BIPARTITE_VERTEX_COVER_VALID_UNSAT = {
    "vertices": ["a", "b"],
    "edges": [["a", "b"]],
    "k": 0,
    "tau": 1,
    "sat": False,
    "Vertex_cover": None,
    "unsat_certificate": {
        "type": "matching",
        "matching": [["a", "b"]],
        "tau": 1,
        "proof": "Matching size 1 > k=0.",
        "argument": "Koenig's theorem proves no cover of size <= 0 exists.",
    },
}


@pytest.mark.parametrize(
    "bad_candidate",
    [
        None,
        42,
        "not_a_dict",
        [],
        {},
        # Unhashable elements in vertices
        {**_BIPARTITE_VERTEX_COVER_VALID_SAT, "vertices": [["a"], "b"]},
        {**_BIPARTITE_VERTEX_COVER_VALID_SAT, "vertices": [{"a": 1}, "b"]},
        # Unhashable / malformed elements in edges
        {**_BIPARTITE_VERTEX_COVER_VALID_SAT, "edges": [[{}, "b"]]},
        {**_BIPARTITE_VERTEX_COVER_VALID_SAT, "edges": [["a", ["b"]]]},
        {**_BIPARTITE_VERTEX_COVER_VALID_SAT, "edges": None},
        # Unhashable / malformed Vertex_cover
        {**_BIPARTITE_VERTEX_COVER_VALID_SAT, "Vertex_cover": [["a"]]},
        {**_BIPARTITE_VERTEX_COVER_VALID_SAT, "Vertex_cover": [{"a": 1}]},
        {**_BIPARTITE_VERTEX_COVER_VALID_SAT, "Vertex_cover": None},
        # Bool metrics
        {**_BIPARTITE_VERTEX_COVER_VALID_SAT, "k": True},
        {**_BIPARTITE_VERTEX_COVER_VALID_SAT, "tau": True},
        {**_BIPARTITE_VERTEX_COVER_VALID_SAT, "sat": 1},
        # Missing / corrupt / cross-modality certificates
        {**_BIPARTITE_VERTEX_COVER_VALID_SAT, "sat_certificate": 123},
        {**_BIPARTITE_VERTEX_COVER_VALID_SAT, "sat_certificate": {"type": "matching", "matching": [["a", "b"]]}},
        {**_BIPARTITE_VERTEX_COVER_VALID_SAT, "sat_certificate": {"type": "vertex_cover", "cover": [["a"]]}},
        {**_BIPARTITE_VERTEX_COVER_VALID_UNSAT, "unsat_certificate": None},
        {**_BIPARTITE_VERTEX_COVER_VALID_UNSAT, "unsat_certificate": "UNSAT"},
        {**_BIPARTITE_VERTEX_COVER_VALID_UNSAT, "unsat_certificate": {"type": "vertex_cover", "cover": ["a"]}},
        {**_BIPARTITE_VERTEX_COVER_VALID_UNSAT, "unsat_certificate": {"type": "matching", "matching": [[{}, "b"]]}},
    ],
)
def test_bipartite_vertex_cover_verify_candidate_never_raises(bad_candidate):
    ok, reason = bipartite_vertex_cover_verify_candidate(bad_candidate)
    assert ok is False
    assert isinstance(reason, str) and len(reason) > 0


# ===========================================================================
# parallel_workflow_cover: verify_candidate never raises on malformed inputs (P5 [candidate-contract])
# ===========================================================================

_PARALLEL_WORKFLOW_COVER_VALID_SAT = {
    "entities": ["A", "B"],
    "dependencies": [["A", "B"]],
    "workers": 1,
    "sat": True,
    "Chain_cover": [["A", "B"]],
    "Order": ["A", "B"],
    "Antichain_size": 1,
    "Antichain_members": ["A"],
    "sat_certificate": {"type": "chain_cover", "cover": [["A", "B"]]},
    "unsat_certificate": None,
}

_PARALLEL_WORKFLOW_COVER_VALID_UNSAT = {
    "entities": ["A", "B"],
    "dependencies": [],
    "workers": 1,
    "sat": False,
    "Chain_cover": None,
    "Order": None,
    "Antichain_size": 2,
    "Antichain_members": ["A", "B"],
    "sat_certificate": None,
    "unsat_certificate": {
        "type": "antichain",
        "members": ["A", "B"],
        "proof": "Antichain of size 2 > workers=1.",
    },
}


@pytest.mark.parametrize(
    "bad_candidate",
    [
        None,
        42,
        "not_a_dict",
        [],
        {},
        # Unhashable elements in entities
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "entities": [["A"], "B"]},
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "entities": [{"A": 1}, "B"]},
        # Unhashable / malformed elements in dependencies
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "dependencies": [[{}, "B"]]},
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "dependencies": [["A", ["B"]]]},
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "dependencies": None},
        # Unhashable / malformed Chain_cover, Order, Antichain_members
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "Chain_cover": [[["A"], "B"]]},
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "Order": [["A"], "B"]},
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "Antichain_members": [["A"]]},
        {**_PARALLEL_WORKFLOW_COVER_VALID_UNSAT, "unsat_certificate": {"type": "antichain", "members": [["A"], "B"]}},
        {**_PARALLEL_WORKFLOW_COVER_VALID_UNSAT, "unsat_certificate": {"type": "cycle", "cycle": [[{}, "B"]]}},
        # Bool metrics
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "workers": True},
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "Antichain_size": True},
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "n": True},
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "sat": 1},
        # Missing / corrupt / cross-modality certificates
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "sat_certificate": None},
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "sat_certificate": "SAT"},
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "sat_certificate": {"type": "antichain", "members": ["A"]}},
        {**_PARALLEL_WORKFLOW_COVER_VALID_SAT, "unsat_certificate": {"type": "antichain", "members": ["A", "B"]}},
        {**_PARALLEL_WORKFLOW_COVER_VALID_UNSAT, "unsat_certificate": None},
        {**_PARALLEL_WORKFLOW_COVER_VALID_UNSAT, "unsat_certificate": "UNSAT"},
        {**_PARALLEL_WORKFLOW_COVER_VALID_UNSAT, "unsat_certificate": {"type": "chain_cover", "cover": [["A"], ["B"]]}},
        {**_PARALLEL_WORKFLOW_COVER_VALID_UNSAT, "sat_certificate": {"type": "chain_cover", "cover": [["A"]]}},
    ],
)
def test_parallel_workflow_cover_verify_candidate_never_raises(bad_candidate):
    ok, reason = parallel_workflow_cover_verify_candidate(bad_candidate)
    assert ok is False
    assert isinstance(reason, str) and len(reason) > 0


# ===========================================================================
# binary_clause_logic: verify_candidate never raises on malformed inputs (P5 [candidate-contract])
# ===========================================================================

_BINARY_CLAUSE_LOGIC_VALID_SAT = {
    "propositions": ["a", "b"],
    "clauses": [
        {"type": "assertion", "lit": {"var": "a", "negated": False}},
        {
            "type": "implication",
            "ante": {"var": "a", "negated": False},
            "cons": {"var": "b", "negated": True},
        },
    ],
    "sat": True,
    "Model": {"a": True, "b": False},
    "true_count": 1,
    "uniqueness_by": "unique",
    "sat_certificate": {
        "type": "truth_assignment",
        "assignment": {"a": True, "b": False},
    },
    "contradiction_var": None,
    "contradiction_scc": None,
    "unsat_reason": None,
    "unsat_certificate": None,
}

_BINARY_CLAUSE_LOGIC_VALID_UNSAT = {
    "propositions": ["a"],
    "clauses": [
        {"type": "assertion", "lit": {"var": "a", "negated": False}},
        {"type": "assertion", "lit": {"var": "a", "negated": True}},
    ],
    "sat": False,
    "Model": None,
    "true_count": None,
    "uniqueness_by": None,
    "sat_certificate": None,
    "contradiction_var": "a",
    "contradiction_scc": ["a", "\u00aca"],
    "unsat_reason": "contradiction",
    "unsat_certificate": {
        "type": "contradiction",
        "var": "a",
        "scc": ["a", "\u00aca"],
        "proof": "a and its negation lie in the same SCC.",
    },
}


@pytest.mark.parametrize(
    "bad_candidate",
    [
        None,
        42,
        "not_a_dict",
        [],
        {},
        # Unhashable elements in propositions
        {**_BINARY_CLAUSE_LOGIC_VALID_SAT, "propositions": [["a"], "b"]},
        {**_BINARY_CLAUSE_LOGIC_VALID_SAT, "propositions": [{"a": 1}, "b"]},
        # Unhashable / malformed elements in clauses
        {**_BINARY_CLAUSE_LOGIC_VALID_SAT, "clauses": ["not_a_dict"]},
        {**_BINARY_CLAUSE_LOGIC_VALID_SAT, "clauses": [{"type": ["assertion"]}]},
        {
            **_BINARY_CLAUSE_LOGIC_VALID_SAT,
            "clauses": [{"type": "assertion", "lit": {"var": ["a"], "negated": False}}],
        },
        {
            **_BINARY_CLAUSE_LOGIC_VALID_SAT,
            "clauses": [{"type": "assertion", "lit": {"var": {"a": 1}, "negated": False}}],
        },
        {
            **_BINARY_CLAUSE_LOGIC_VALID_SAT,
            "clauses": [
                {
                    "type": "disjunction",
                    "literals": [
                        {"var": ["a"], "negated": False},
                        {"var": "b", "negated": False},
                    ],
                }
            ],
        },
        # Unhashable elements in contradiction_scc / unsat_certificate.scc
        {**_BINARY_CLAUSE_LOGIC_VALID_UNSAT, "contradiction_scc": [["a"], "\u00aca"]},
        {
            **_BINARY_CLAUSE_LOGIC_VALID_UNSAT,
            "unsat_certificate": {
                "type": "contradiction",
                "var": "a",
                "scc": [["a"], "\u00aca"],
            },
        },
        # Bool / int-bool confusion metrics
        {**_BINARY_CLAUSE_LOGIC_VALID_SAT, "true_count": True},
        {**_BINARY_CLAUSE_LOGIC_VALID_SAT, "sat": 1},
        {
            **_BINARY_CLAUSE_LOGIC_VALID_SAT,
            "clauses": [{"type": "assertion", "lit": {"var": "a", "negated": 1}}],
        },
        {**_BINARY_CLAUSE_LOGIC_VALID_SAT, "Model": {"a": 1, "b": 0}},
        # Missing / corrupt / cross-modality certificates
        {**_BINARY_CLAUSE_LOGIC_VALID_SAT, "sat_certificate": None},
        {**_BINARY_CLAUSE_LOGIC_VALID_SAT, "sat_certificate": "SAT"},
        {
            **_BINARY_CLAUSE_LOGIC_VALID_SAT,
            "sat_certificate": {"type": "contradiction", "var": "a", "scc": ["a", "\u00aca"]},
        },
        {
            **_BINARY_CLAUSE_LOGIC_VALID_SAT,
            "unsat_certificate": {"type": "contradiction", "var": "a", "scc": ["a", "\u00aca"]},
        },
        {**_BINARY_CLAUSE_LOGIC_VALID_UNSAT, "unsat_certificate": None},
        {**_BINARY_CLAUSE_LOGIC_VALID_UNSAT, "unsat_certificate": "UNSAT"},
        {
            **_BINARY_CLAUSE_LOGIC_VALID_UNSAT,
            "unsat_certificate": {"type": "truth_assignment", "assignment": {"a": True}},
        },
        {
            **_BINARY_CLAUSE_LOGIC_VALID_UNSAT,
            "sat_certificate": {"type": "truth_assignment", "assignment": {"a": True}},
        },
    ],
)
def test_binary_clause_logic_verify_candidate_never_raises(bad_candidate):
    ok, reason = binary_clause_logic_verify_candidate(bad_candidate)
    assert ok is False
    assert isinstance(reason, str) and len(reason) > 0


# ===========================================================================
# critical_path_scheduling: verify_candidate never raises on malformed inputs (P5 [candidate-contract])
# ===========================================================================

_CRITICAL_PATH_SCHEDULING_VALID_SAT = {
    "theory": "critical_path_scheduling",
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"]],
    "durations": {"A": 3, "B": 4, "C": 2},
    "deadline": 9,
    "sat": True,
    "critical_path_length": 9,
    "critical_path": ["A", "B", "C"],
    "Order": ["A", "B", "C"],
    "sat_certificate": {
        "type": "schedule",
        "schedule": {"A": 0, "B": 3, "C": 7},
        "makespan": 9,
    },
    "unsat_certificate": None,
}

_CRITICAL_PATH_SCHEDULING_VALID_UNSAT = {
    "theory": "critical_path_scheduling",
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"]],
    "durations": {"A": 3, "B": 4, "C": 2},
    "deadline": 8,
    "sat": False,
    "critical_path_length": 9,
    "critical_path": ["A", "B", "C"],
    "Order": None,
    "sat_certificate": None,
    "unsat_certificate": {
        "type": "deadline_exceeded",
        "critical_path": ["A", "B", "C"],
        "critical_path_duration": 9,
        "proof": "Critical path A -> B -> C has duration 9 > deadline 8.",
    },
}


def test_critical_path_scheduling_verify_candidate_accepts_valid_baselines():
    assert critical_path_scheduling_verify_candidate(_CRITICAL_PATH_SCHEDULING_VALID_SAT) == (True, "")
    assert critical_path_scheduling_verify_candidate(_CRITICAL_PATH_SCHEDULING_VALID_UNSAT) == (True, "")


@pytest.mark.parametrize(
    "bad_candidate",
    [
        None,
        42,
        "not_a_dict",
        [],
        {},
        # Missing required keys
        {k: v for k, v in _CRITICAL_PATH_SCHEDULING_VALID_SAT.items() if k != "entities"},
        {k: v for k, v in _CRITICAL_PATH_SCHEDULING_VALID_SAT.items() if k != "durations"},
        {k: v for k, v in _CRITICAL_PATH_SCHEDULING_VALID_SAT.items() if k != "deadline"},
        {k: v for k, v in _CRITICAL_PATH_SCHEDULING_VALID_SAT.items() if k != "sat"},
        {k: v for k, v in _CRITICAL_PATH_SCHEDULING_VALID_SAT.items() if k != "critical_path_length"},
        {k: v for k, v in _CRITICAL_PATH_SCHEDULING_VALID_SAT.items() if k != "critical_path"},
        # Unhashable elements in entities, dependencies, Order, critical_path, unsat_certificate
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "entities": [["A"], "B", "C"]},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "entities": [{"A": 1}, "B", "C"]},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "dependencies": [[{}, "B"], ["B", "C"]]},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "dependencies": [["A", ["B"]], ["B", "C"]]},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "Order": [["A"], "B", "C"]},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "Order": [{"A": 1}, "B", "C"]},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "critical_path": [["A"], "B", "C"]},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "critical_path": [{"A": 1}, "B", "C"]},
        {
            **_CRITICAL_PATH_SCHEDULING_VALID_UNSAT,
            "unsat_certificate": {
                "type": "deadline_exceeded",
                "critical_path": [["A"], "B", "C"],
                "critical_path_duration": 9,
                "proof": "bad",
            },
        },
        {
            **_CRITICAL_PATH_SCHEDULING_VALID_UNSAT,
            "unsat_certificate": {
                "type": "deadline_exceeded",
                "critical_path": [{"A": 1}, "B", "C"],
                "critical_path_duration": 9,
                "proof": "bad",
            },
        },
        # Bool-as-int and int-as-bool confusions
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "durations": {"A": True, "B": 4, "C": 2}},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "deadline": True},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "critical_path_length": True},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "sat": 1},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "n": True},
        {
            **_CRITICAL_PATH_SCHEDULING_VALID_SAT,
            "sat_certificate": {
                "type": "schedule",
                "schedule": {"A": 0, "B": 3, "C": 7},
                "makespan": True,
            },
        },
        {
            **_CRITICAL_PATH_SCHEDULING_VALID_SAT,
            "sat_certificate": {
                "type": "schedule",
                "schedule": {"A": False, "B": 3, "C": 7},
                "makespan": 9,
            },
        },
        # Missing / corrupt / cross-modality certificates
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "sat_certificate": None},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "sat_certificate": "SAT"},
        {
            **_CRITICAL_PATH_SCHEDULING_VALID_SAT,
            "sat_certificate": {
                "type": "deadline_exceeded",
                "schedule": {"A": 0, "B": 3, "C": 7},
                "makespan": 9,
            },
        },
        {
            **_CRITICAL_PATH_SCHEDULING_VALID_SAT,
            "unsat_certificate": _CRITICAL_PATH_SCHEDULING_VALID_UNSAT["unsat_certificate"],
        },
        {**_CRITICAL_PATH_SCHEDULING_VALID_UNSAT, "unsat_certificate": None},
        {**_CRITICAL_PATH_SCHEDULING_VALID_UNSAT, "unsat_certificate": "UNSAT"},
        {
            **_CRITICAL_PATH_SCHEDULING_VALID_UNSAT,
            "unsat_certificate": {
                "type": "schedule",
                "critical_path": ["A", "B", "C"],
                "critical_path_duration": 9,
                "proof": "wrong type",
            },
        },
        {
            **_CRITICAL_PATH_SCHEDULING_VALID_UNSAT,
            "sat_certificate": _CRITICAL_PATH_SCHEDULING_VALID_SAT["sat_certificate"],
        },
        # Invalid / non-dict / contradictory semantics block
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "semantics": "bad"},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "semantics": {"unknown": True}},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "semantics": {"deadline_inclusive": False}},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "semantics": {"deadline_inclusive": 1}},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "semantics": {"unlimited_parallelism": False}},
        {**_CRITICAL_PATH_SCHEDULING_VALID_SAT, "semantics": {"dependency_direction": "start_to_finish"}},
    ],
)
def test_critical_path_scheduling_verify_candidate_never_raises(bad_candidate):
    ok, reason = critical_path_scheduling_verify_candidate(bad_candidate)
    assert ok is False
    assert isinstance(reason, str) and len(reason) > 0


# ===========================================================================
# temporal_clause_logic: verify_candidate never raises on malformed inputs (P5 [candidate-contract])
# ===========================================================================

_TEMPORAL_CLAUSE_LOGIC_VALID_SAT = {
    "theory": "temporal_clause_logic",
    "propositions": ["a", "b"],
    "horizon": 1,
    "clauses": [
        {"type": "assertion", "lit": {"var": "a", "negated": False, "step": 0}},
        {
            "type": "implication",
            "ante": {"var": "a", "negated": False, "step": 0},
            "cons": {"var": "b", "negated": True, "step": 0},
        },
        {
            "type": "disjunction",
            "literals": [
                {"var": "b", "negated": False, "step": 0},
                {"var": "a", "negated": True, "step": 1},
            ],
        },
        {
            "type": "implication",
            "ante": {"var": "a", "negated": True, "step": 1},
            "cons": {"var": "b", "negated": False, "step": 1},
        },
    ],
    "sat": True,
    "Model": {"a": [True, False], "b": [False, True]},
    "true_count": 2,
    "uniqueness_by": "generator_admission",
    "sat_certificate": {
        "type": "truth_assignment",
        "assignment": {"a": [True, False], "b": [False, True]},
    },
    "contradiction_var": None,
    "contradiction_step": None,
    "contradiction_scc": None,
    "unsat_reason": None,
    "unsat_certificate": None,
}

_TEMPORAL_CLAUSE_LOGIC_VALID_UNSAT = {
    "theory": "temporal_clause_logic",
    "propositions": ["a"],
    "horizon": 1,
    "clauses": [
        {"type": "assertion", "lit": {"var": "a", "negated": False, "step": 0}},
        {"type": "assertion", "lit": {"var": "a", "negated": True, "step": 0}},
    ],
    "sat": False,
    "Model": None,
    "true_count": None,
    "uniqueness_by": None,
    "sat_certificate": None,
    "contradiction_var": "a",
    "contradiction_step": 0,
    "contradiction_scc": [
        {"var": "a", "step": 0, "negated": False},
        {"var": "a", "step": 0, "negated": True},
    ],
    "unsat_reason": "contradiction",
    "unsat_certificate": {
        "type": "contradiction",
        "var": "a",
        "step": 0,
        "scc": [
            {"var": "a", "step": 0, "negated": False},
            {"var": "a", "step": 0, "negated": True},
        ],
        "proof": "a at step 0 and its negation lie in the same SCC.",
    },
}


def test_temporal_clause_logic_verify_candidate_accepts_valid_baselines():
    assert temporal_clause_logic_verify_candidate(_TEMPORAL_CLAUSE_LOGIC_VALID_SAT) == (True, "")
    assert temporal_clause_logic_verify_candidate(_TEMPORAL_CLAUSE_LOGIC_VALID_UNSAT) == (True, "")


@pytest.mark.parametrize(
    "bad_candidate",
    [
        None,
        42,
        "not_a_dict",
        [],
        {},
        # Missing required keys
        {k: v for k, v in _TEMPORAL_CLAUSE_LOGIC_VALID_SAT.items() if k != "propositions"},
        {k: v for k, v in _TEMPORAL_CLAUSE_LOGIC_VALID_SAT.items() if k != "clauses"},
        {k: v for k, v in _TEMPORAL_CLAUSE_LOGIC_VALID_SAT.items() if k != "horizon"},
        {k: v for k, v in _TEMPORAL_CLAUSE_LOGIC_VALID_SAT.items() if k != "sat"},
        # Unhashable elements in propositions, clauses, contradiction_scc, unsat_certificate.scc
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "propositions": [["a"], "b"]},
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "propositions": [{"a": 1}, "b"]},
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "clauses": ["not_a_dict"]},
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "clauses": [{"type": ["assertion"]}]},
        {
            **_TEMPORAL_CLAUSE_LOGIC_VALID_SAT,
            "clauses": [{"type": "assertion", "lit": {"var": ["a"], "negated": False, "step": 0}}],
        },
        {
            **_TEMPORAL_CLAUSE_LOGIC_VALID_SAT,
            "clauses": [{"type": "assertion", "lit": {"var": {"a": 1}, "negated": False, "step": 0}}],
        },
        {
            **_TEMPORAL_CLAUSE_LOGIC_VALID_SAT,
            "clauses": [
                {
                    "type": "disjunction",
                    "literals": [
                        {"var": ["a"], "negated": False, "step": 0},
                        {"var": "b", "negated": False, "step": 0},
                    ],
                }
            ],
        },
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_UNSAT, "contradiction_var": ["a"]},
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_UNSAT, "contradiction_scc": [["a"], "b"]},
        {
            **_TEMPORAL_CLAUSE_LOGIC_VALID_UNSAT,
            "contradiction_scc": [{"var": ["a"], "step": 0, "negated": False}],
        },
        {
            **_TEMPORAL_CLAUSE_LOGIC_VALID_UNSAT,
            "unsat_certificate": {
                "type": "contradiction",
                "var": "a",
                "step": 0,
                "scc": [{"var": ["a"], "step": 0, "negated": False}],
                "proof": "bad",
            },
        },
        # Bool-as-int and int-as-bool confusions
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "horizon": True},
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "sat": 1},
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "true_count": True},
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "n": True},
        {
            **_TEMPORAL_CLAUSE_LOGIC_VALID_SAT,
            "clauses": [{"type": "assertion", "lit": {"var": "a", "negated": False, "step": True}}],
        },
        {
            **_TEMPORAL_CLAUSE_LOGIC_VALID_SAT,
            "clauses": [{"type": "assertion", "lit": {"var": "a", "negated": 1, "step": 0}}],
        },
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "Model": {"a": [1, 0], "b": [0, 1]}},
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_UNSAT, "contradiction_step": True},
        {
            **_TEMPORAL_CLAUSE_LOGIC_VALID_UNSAT,
            "unsat_certificate": {
                **_TEMPORAL_CLAUSE_LOGIC_VALID_UNSAT["unsat_certificate"],
                "step": True,
            },
        },
        # Missing / corrupt / cross-modality certificates
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "sat_certificate": None},
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "sat_certificate": "SAT"},
        {
            **_TEMPORAL_CLAUSE_LOGIC_VALID_SAT,
            "sat_certificate": {
                "type": "contradiction",
                "assignment": {"a": [True, False], "b": [False, True]},
            },
        },
        {
            **_TEMPORAL_CLAUSE_LOGIC_VALID_SAT,
            "unsat_certificate": _TEMPORAL_CLAUSE_LOGIC_VALID_UNSAT["unsat_certificate"],
        },
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_UNSAT, "unsat_certificate": None},
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_UNSAT, "unsat_certificate": "UNSAT"},
        {
            **_TEMPORAL_CLAUSE_LOGIC_VALID_UNSAT,
            "unsat_certificate": {
                "type": "truth_assignment",
                "var": "a",
                "step": 0,
                "scc": _TEMPORAL_CLAUSE_LOGIC_VALID_UNSAT["contradiction_scc"],
                "proof": "wrong type",
            },
        },
        {
            **_TEMPORAL_CLAUSE_LOGIC_VALID_UNSAT,
            "sat_certificate": _TEMPORAL_CLAUSE_LOGIC_VALID_SAT["sat_certificate"],
        },
        # Invalid / non-dict / contradictory semantics block
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "semantics": "bad"},
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "semantics": {"unknown": True}},
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "semantics": {"horizon_steps_inclusive": False}},
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "semantics": {"horizon_steps_inclusive": 1}},
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "semantics": {"stepless_quantification": "exists_step"}},
        {**_TEMPORAL_CLAUSE_LOGIC_VALID_SAT, "semantics": {"implication_direction": "cons_implies_ante"}},
    ],
)
def test_temporal_clause_logic_verify_candidate_never_raises(bad_candidate):
    ok, reason = temporal_clause_logic_verify_candidate(bad_candidate)
    assert ok is False
    assert isinstance(reason, str) and len(reason) > 0
