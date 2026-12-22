"""
R4 [internal-invariants] - Topological Proof Soundness.

Cycle, ordering, and path certificate checkers must enforce structural topology,
not just set membership. Three required properties for each cert type:
  Cycle cert:   (1) non-empty  (2) every edge in spec  (3) continuity + closure
  Ordering cert: (1) bijection with entity set  (2) all precedence edges respected
  Path cert:    (1) non-empty  (2) simple (no repeated vertices)
                (3) step-continuous (every consecutive pair is a spec edge)
                (4) path weight > deadline

Internal functions are imported directly for surgical cert-level coverage.
See docs/guides/code_audit_criteria.md R4 [internal-invariants].
"""

import pytest

from theories.critical_path_scheduling.certifying_verifier import verify_unsat_path
from theories.critical_path_scheduling.verifier import _check_critical_path
from theories.step_precedence.verifier import _check_cycle_cert, _check_ordering

# ---------------------------------------------------------------------------
# Inline spec fixtures
# ---------------------------------------------------------------------------

_CYCLIC_DEPS = [["A", "B"], ["B", "C"], ["C", "A"]]

_DAG_DEPS = [["A", "B"], ["B", "C"]]
_DAG_ENTITIES = ["A", "B", "C"]

_CRITICAL_PATH_SCHEDULING_SPEC_UNSAT = {
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"]],
    "durations": {"A": 3, "B": 4, "C": 2},
    "deadline": 8,
}


# ===========================================================================
# Cycle certificate invariants
# ===========================================================================

def test_cycle_cert_empty_list_rejected():
    ok, msg = _check_cycle_cert([], _CYCLIC_DEPS)
    assert ok is False
    assert "empty" in msg.lower()


def test_cycle_cert_edge_not_in_dependencies():
    # A->C is not in _CYCLIC_DEPS; must be caught as a phantom edge
    ok, msg = _check_cycle_cert([["A", "C"], ["C", "A"]], _CYCLIC_DEPS)
    assert ok is False
    assert "not in spec" in msg


def test_cycle_cert_broken_continuity_mid_walk():
    # A->B (valid), then C->A (valid) - but B != C so the walk breaks at the junction
    ok, msg = _check_cycle_cert([["A", "B"], ["C", "A"]], _CYCLIC_DEPS)
    assert ok is False
    assert "continuous" in msg.lower()


def test_cycle_cert_non_2tuple_edge_rejected():
    ok, msg = _check_cycle_cert([["A", "B", "X"], ["B", "C"], ["C", "A"]], _CYCLIC_DEPS)
    assert ok is False
    assert "2-tuple" in msg


def test_cycle_cert_valid_baseline():
    ok, msg = _check_cycle_cert([["A", "B"], ["B", "C"], ["C", "A"]], _CYCLIC_DEPS)
    assert ok is True
    assert msg == ""


# ===========================================================================
# Ordering certificate invariants
# ===========================================================================

def test_ordering_cert_missing_entity_rejected():
    ok, msg = _check_ordering(["A", "B"], _DAG_ENTITIES, _DAG_DEPS)
    assert ok is False
    assert "bijection" in msg.lower()


def test_ordering_cert_extra_entity_rejected():
    ok, msg = _check_ordering(["A", "B", "C", "D"], _DAG_ENTITIES, _DAG_DEPS)
    assert ok is False
    assert "bijection" in msg.lower()


def test_ordering_cert_adjacent_swap_violates_edge():
    # B before A violates the A->B edge
    ok, msg = _check_ordering(["B", "A", "C"], _DAG_ENTITIES, _DAG_DEPS)
    assert ok is False
    assert "violated" in msg.lower()


def test_ordering_cert_valid_baseline():
    ok, msg = _check_ordering(["A", "B", "C"], _DAG_ENTITIES, _DAG_DEPS)
    assert ok is True
    assert msg == ""


# ===========================================================================
# Path certificate invariants  (verify_unsat_path)
# ===========================================================================

def test_path_cert_empty_rejected():
    result = verify_unsat_path([], _CRITICAL_PATH_SCHEDULING_SPEC_UNSAT)
    assert result["valid"] is False
    assert "empty" in result["violation"].lower()


def test_path_cert_non_simple_rejected():
    # A->B->A: A repeats - not a simple path
    result = verify_unsat_path(["A", "B", "A"], _CRITICAL_PATH_SCHEDULING_SPEC_UNSAT)
    assert result["valid"] is False
    assert "simple" in result["violation"].lower() or "repeated" in result["violation"].lower()


def test_path_cert_broken_edge_continuity():
    # A->C is not in spec deps [A->B, B->C]
    result = verify_unsat_path(["A", "C"], _CRITICAL_PATH_SCHEDULING_SPEC_UNSAT)
    assert result["valid"] is False
    assert "edge" in result["violation"].lower()


def test_path_cert_weight_not_exceeding_deadline():
    # A->B->C weight=9, deadline=10 - 9 is not > 10, so not a valid UNSAT cert
    spec = {**_CRITICAL_PATH_SCHEDULING_SPEC_UNSAT, "deadline": 10}
    result = verify_unsat_path(["A", "B", "C"], spec)
    assert result["valid"] is False
    assert "deadline" in result["violation"].lower()


def test_path_cert_valid_baseline():
    # A->B->C weight=9 > deadline=8 - valid UNSAT cert
    result = verify_unsat_path(["A", "B", "C"], _CRITICAL_PATH_SCHEDULING_SPEC_UNSAT)
    assert result["valid"] is True


# ===========================================================================
# Cycle cert: malformed edge shape must not crash via lookahead indexing
# ===========================================================================

@pytest.mark.parametrize("poison_edge", [
    (),              # len 0: fails 2-tuple check before any index access
    None,            # not a list/tuple at all
    ["A", "B", 42], # len 3: fails 2-tuple check
    ["B"],          # len 1: edge[0] succeeds; edge[1] would IndexError if arity check absent
    ("B",),         # same as ["B"] but as a tuple
])
def test_cycle_cert_lookahead_poisoning_does_not_crash(poison_edge):
    edges = [["A", "B"], poison_edge, ["C", "A"]]
    ok, msg = _check_cycle_cert(edges, _CYCLIC_DEPS)
    assert ok is False
    assert "2-tuple" in msg


def test_cycle_cert_rejects_closure_discontinuity():
    # Interior edges connect (A->B then B->C) but the closing step fails: C != A.
    # Both edges are in _CYCLIC_DEPS so the edge-membership check passes; only the
    # wrapping modular case seq[k-1][1] != seq[0][0] triggers the continuity error.
    ok, msg = _check_cycle_cert([["A", "B"], ["B", "C"]], _CYCLIC_DEPS)
    assert ok is False
    assert "continuous" in msg.lower()


# ===========================================================================
# critical_path cert: duplicate vertex check fires before edge-step check
# ===========================================================================

def test_path_certificate_rejects_non_simple_walk():
    # Walk [A, B, A]: A repeats. Duplicate check (step 3) fires before edge
    # membership check (step 4) - correct guard order in _check_critical_path.
    entity_set = {"A", "B", "C"}
    edge_set = {("A", "B"), ("B", "C")}
    durations = {"A": 3, "B": 4, "C": 2}
    result, msg = _check_critical_path(
        {"critical_path": ["A", "B", "A"]},
        entity_set, edge_set, durations, stored_critical_path_length=9, require_cert=True,
    )
    assert result is False
    assert "duplicate" in msg
