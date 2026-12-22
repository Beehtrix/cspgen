"""
Solver-level property tests for theories/bipartite_vertex_cover/solver.py.

Goal: verify structural invariants, formal_record keys, SAT/UNSAT witness
content, and make_twin / make_unconstrained contracts for
BipartiteVertexCoverTheory. Koenig's theorem: tau(G) = nu(G) for bipartite G.
"""

import pytest

from theories.base import SpecContractError
from theories.bipartite_vertex_cover.solver import BipartiteVertexCoverTheory

_THEORY = BipartiteVertexCoverTheory()


def test_k22_sat(k22_spec):
    result = _THEORY.solve(k22_spec)
    assert result.sat is True
    assert result.formal_record["tau"] == 2
    assert len(result.formal_record["Vertex_cover"]) == 2
    assert result.formal_record["sat_certificate"] == "SAT"
    assert result.formal_record["unsat_certificate"] is None
    assert result.model is not None
    assert "cover" in result.model


def test_k22_unsat(k22_unsat_spec):
    result = _THEORY.solve(k22_unsat_spec)
    assert result.sat is False
    assert result.formal_record["tau"] == 2
    assert result.formal_record["Vertex_cover"] is None
    assert result.formal_record["sat_certificate"] is None
    cert = result.formal_record["unsat_certificate"]
    assert cert is not None
    assert cert["type"] == "matching"
    assert len(cert["matching"]) == 2
    # matching edges must be vertex-disjoint
    endpoints = [v for edge in cert["matching"] for v in edge]
    assert len(endpoints) == len(set(endpoints)), "matching edges must be vertex-disjoint"


def test_path_sat():
    # a-b-c path, tau=1; vertex b covers both edges
    spec = {
        "theory": "bipartite_vertex_cover",
        "vertices": ["a", "b", "c"],
        "edges": [["a", "b"], ["b", "c"]],
        "k": 1,
    }
    result = _THEORY.solve(spec)
    assert result.sat is True
    assert result.formal_record["tau"] == 1
    assert result.formal_record["Vertex_cover"] == ["b"]


def test_star_k1_3_sat():
    # Star K_{1,3}: center c connected to a,b,d; tau=1
    spec = {
        "theory": "bipartite_vertex_cover",
        "vertices": ["a", "b", "c", "d"],
        "edges": [["c", "a"], ["c", "b"], ["c", "d"]],
        "k": 1,
    }
    result = _THEORY.solve(spec)
    assert result.sat is True
    assert result.formal_record["tau"] == 1
    assert result.formal_record["Vertex_cover"] == ["c"]


def test_empty_edges_sat():
    spec = {
        "theory": "bipartite_vertex_cover",
        "vertices": ["a", "b"],
        "edges": [],
        "k": 0,
    }
    result = _THEORY.solve(spec)
    assert result.sat is True
    assert result.formal_record["tau"] == 0
    assert result.formal_record["Vertex_cover"] == []


def test_non_bipartite_raises():
    spec = {
        "theory": "bipartite_vertex_cover",
        "vertices": ["a", "b", "c"],
        "edges": [["a", "b"], ["b", "c"], ["a", "c"]],
        "k": 1,
    }
    with pytest.raises(SpecContractError):
        _THEORY.solve(spec)


def test_formal_record_keys_present_sat(k22_spec):
    result = _THEORY.solve(k22_spec)
    for key in ("tau", "Vertex_cover", "Max_matching", "sat_certificate", "unsat_certificate"):
        assert key in result.formal_record, f"missing key {key!r}"


def test_formal_record_keys_present_unsat(k22_unsat_spec):
    result = _THEORY.solve(k22_unsat_spec)
    for key in ("tau", "Vertex_cover", "Max_matching", "sat_certificate", "unsat_certificate"):
        assert key in result.formal_record, f"missing key {key!r}"


def test_make_twin_gives_unsat(k22_spec):
    twin = _THEORY.make_twin(k22_spec)
    result = _THEORY.solve(twin)
    assert result.sat is False
    assert twin["k"] == 1  # tau=2 -> k=1


def test_make_unconstrained_gives_sat(k22_unsat_spec):
    unconstrained = _THEORY.make_unconstrained(k22_unsat_spec)
    result = _THEORY.solve(unconstrained)
    assert result.sat is True


def test_make_twin_empty_graph_raises():
    spec = {
        "theory": "bipartite_vertex_cover",
        "vertices": ["a", "b"],
        "edges": [],
        "k": 0,
    }
    with pytest.raises(ValueError):
        _THEORY.make_twin(spec)
