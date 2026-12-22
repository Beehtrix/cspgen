"""
Gate chain integration tests for bipartite_vertex_cover theory.

Goal: verify that run_gates() correctly certifies a valid SAT/UNSAT twin
pair and correctly rejects each gate failure mode (Gate 1, Gate 2).

Theory: SAT iff min vertex cover size tau(G) <= k (Koenig's theorem).
Scalar bound: k. Gate 3 is applicable (has_scalar_bound()=True).

Scope: one full-chain regression pin per certified instance, plus one test
per gate exit path.
"""

from theories.bipartite_vertex_cover.solver import BipartiteVertexCoverTheory
from verifiers.gates import run_gates

_THEORY = BipartiteVertexCoverTheory()


def _path_spec(k: int) -> dict:
    # 3-vertex path: a-b-c (bipartite: {a,c} vs {b}), tau=1
    return {
        "theory": "bipartite_vertex_cover",
        "vertices": ["a", "b", "c"],
        "edges": [["a", "b"], ["b", "c"]],
        "k": k,
    }


# ---------------------------------------------------------------------------
# Full gate chain -- regression pins
# ---------------------------------------------------------------------------

def test_k22_full_gate_chain(k22_spec):
    result_sat = _THEORY.solve(k22_spec)
    result_unsat = _THEORY.solve(_THEORY.make_twin(k22_spec))
    assert result_sat.sat
    assert not result_unsat.sat
    gate = run_gates(k22_spec, result_sat, result_unsat)
    assert gate.passed, f"Gate {gate.gate} failed: {gate.signal}"


def test_star_k1_3_gate_chain():
    # Star K_{1,3}: tau=1
    spec = {
        "theory": "bipartite_vertex_cover",
        "vertices": ["a", "b", "c", "d"],
        "edges": [["c", "a"], ["c", "b"], ["c", "d"]],
        "k": 1,
    }
    result_sat = _THEORY.solve(spec)
    result_unsat = _THEORY.solve(_THEORY.make_twin(spec))
    assert result_sat.sat
    assert not result_unsat.sat
    gate = run_gates(spec, result_sat, result_unsat)
    assert gate.passed, f"Gate {gate.gate} failed: {gate.signal}"


def test_path_gate_chain():
    # a-b-c path, tau=1
    spec = _path_spec(k=1)
    result_sat = _THEORY.solve(spec)
    result_unsat = _THEORY.solve(_THEORY.make_twin(spec))
    assert result_sat.sat
    assert not result_unsat.sat
    gate = run_gates(spec, result_sat, result_unsat)
    assert gate.passed, f"Gate {gate.gate} failed: {gate.signal}"


def test_disjoint_pair_gate_chain():
    # 2K_2: two disjoint edges, tau=2
    spec = {
        "theory": "bipartite_vertex_cover",
        "vertices": ["a", "b", "c", "d"],
        "edges": [["a", "b"], ["c", "d"]],
        "k": 2,
    }
    result_sat = _THEORY.solve(spec)
    result_unsat = _THEORY.solve(_THEORY.make_twin(spec))
    assert result_sat.sat
    assert not result_unsat.sat
    gate = run_gates(spec, result_sat, result_unsat)
    assert gate.passed, f"Gate {gate.gate} failed: {gate.signal}"


# ---------------------------------------------------------------------------
# Gate failure paths
# ---------------------------------------------------------------------------

def test_gate1_sat_twin_unsat(k22_spec):
    # Gate 1: original spec must be SAT -- provide UNSAT result for it
    result_unsat = _THEORY.solve(_THEORY.make_twin(k22_spec))
    gate = run_gates(k22_spec, result_unsat, result_unsat)
    assert not gate.passed
    assert gate.gate == 1


def test_gate2_unsat_twin_sat(k22_spec):
    # Gate 2: twin must be UNSAT -- provide SAT result for the twin
    result_sat = _THEORY.solve(k22_spec)
    gate = run_gates(k22_spec, result_sat, result_sat)
    assert not gate.passed
    assert gate.gate == 2
