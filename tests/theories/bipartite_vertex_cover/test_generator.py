"""
Integration tests for generators/bipartite_vertex_cover/backward_synthesizer.py.

Verifies the generator round-trip: certified output validates against
CertifiedBipartiteVertexCoverSpec, fields are structurally correct, the UNSAT
twin solves UNSAT, and the gate chain passes.
"""

import random

import pytest

from generators.bipartite_vertex_cover.backward_synthesizer import (
    synthesize,
    synthesize_pair,
)
from theories.bipartite_vertex_cover.solver import BipartiteVertexCoverTheory
from theories.bipartite_vertex_cover.spec_models import (
    CertifiedBipartiteVertexCoverSpec,
)
from theories.macro_dag_witness import count_min_vertex_covers
from verifiers.gates import run_gates

_THEORY = BipartiteVertexCoverTheory()


# ---------------------------------------------------------------------------
# Round-trip: certified fields present and correct
# ---------------------------------------------------------------------------

def test_round_trip_returns_dict():
    certified = synthesize(target_tau=2, seed=0)
    assert isinstance(certified, dict)


def test_round_trip_certified_fields_present():
    certified = synthesize(target_tau=2, seed=0)
    for field in (
        "theory", "vertices", "edges", "k", "tau",
        "Vertex_cover", "Max_matching", "sat_certificate", "unsat_certificate", "sat",
    ):
        assert field in certified, f"missing field: {field}"


def test_round_trip_sat_certificate_is_dict():
    certified = synthesize(target_tau=2, seed=0)
    sc = certified["sat_certificate"]
    assert isinstance(sc, dict)
    assert sc["type"] == "vertex_cover"
    assert "cover" in sc


def test_round_trip_unsat_certificate_is_none():
    certified = synthesize(target_tau=2, seed=0)
    assert certified["unsat_certificate"] is None


def test_round_trip_sat_is_true():
    certified = synthesize(target_tau=2, seed=0)
    assert certified["sat"] is True


def test_round_trip_tau_matches_vertex_cover_length():
    certified = synthesize(target_tau=2, seed=0)
    assert certified["tau"] == len(certified["Vertex_cover"])


def test_round_trip_cover_budget_matches_tau():
    certified = synthesize(target_tau=2, seed=0)
    assert certified["k"] == certified["tau"]


def test_round_trip_vertex_cover_subset_of_vertices():
    certified = synthesize(target_tau=2, seed=0)
    vertex_set = set(certified["vertices"])
    for v in certified["Vertex_cover"]:
        assert v in vertex_set, f"Vertex_cover element {v!r} not in vertices"


def test_round_trip_max_matching_is_list():
    certified = synthesize(target_tau=2, seed=0)
    assert isinstance(certified["Max_matching"], list)
    assert len(certified["Max_matching"]) == certified["tau"]


def test_round_trip_cover_covers_all_edges():
    certified = synthesize(target_tau=2, seed=0)
    cover_set = set(certified["Vertex_cover"])
    for edge in certified["edges"]:
        u, v = edge
        assert u in cover_set or v in cover_set, (
            f"edge [{u!r}, {v!r}] not covered by Vertex_cover"
        )


# ---------------------------------------------------------------------------
# Pydantic certified model validation
# ---------------------------------------------------------------------------

def test_certified_model_validates():
    certified = synthesize(target_tau=2, seed=0)
    CertifiedBipartiteVertexCoverSpec.model_validate(certified)


def test_certified_model_validates_larger_tau():
    certified = synthesize(target_tau=3, seed=7)
    CertifiedBipartiteVertexCoverSpec.model_validate(certified)


# ---------------------------------------------------------------------------
# UNSAT twin
# ---------------------------------------------------------------------------

def test_unsat_twin_k_is_tau_minus_one():
    certified = synthesize(target_tau=2, seed=0)
    twin = _THEORY.make_twin(certified)
    assert twin["k"] == certified["tau"] - 1


def test_unsat_twin_is_unsat():
    certified = synthesize(target_tau=2, seed=0)
    twin = _THEORY.make_twin(certified)
    result = _THEORY.solve(twin)
    assert result.sat is False


def test_unsat_twin_matching_disjoint():
    certified = synthesize(target_tau=2, seed=0)
    twin = _THEORY.make_twin(certified)
    result = _THEORY.solve(twin)
    assert result.sat is False
    matching = result.formal_record["Max_matching"]
    endpoints: list[str] = []
    for edge in matching:
        endpoints.extend(edge)
    assert len(endpoints) == len(set(endpoints)), (
        "UNSAT twin matching is not vertex-disjoint"
    )


# ---------------------------------------------------------------------------
# Gate chain passes on certified output
# ---------------------------------------------------------------------------

def test_gate_chain_passes_on_certified_output():
    certified = synthesize(target_tau=2, seed=0)
    result_sat = _THEORY.solve(certified)
    twin = _THEORY.make_twin(certified)
    result_unsat = _THEORY.solve(twin)
    gate_result = run_gates(certified, result_sat, result_unsat)
    assert gate_result.passed is True
    assert gate_result.gate is None


def test_gate_chain_passes_different_seed():
    certified = synthesize(target_tau=2, seed=3)
    result_sat = _THEORY.solve(certified)
    twin = _THEORY.make_twin(certified)
    result_unsat = _THEORY.solve(twin)
    gate_result = run_gates(certified, result_sat, result_unsat)
    assert gate_result.passed is True


# ---------------------------------------------------------------------------
# Polarity guard regression
# ---------------------------------------------------------------------------

def test_polarity_guard_rejects_candidate_when_twin_returns_sat(monkeypatch):
    import generators.bipartite_vertex_cover.backward_synthesizer as mod
    from theories.base import SolveResult

    real_solve = mod._THEORY.solve
    call_count = {"n": 0}

    def patched_solve(spec):
        call_count["n"] += 1
        if call_count["n"] <= 2:
            return real_solve(spec)
        return SolveResult(sat=True, formal_record={}, model={})

    monkeypatch.setattr(mod._THEORY, "solve", patched_solve)
    with pytest.raises(RuntimeError):
        synthesize(target_tau=2, max_retries=1, seed=0)
    assert call_count["n"] >= 3, (
        f"patched solve called {call_count['n']} times -- polarity guard not reached; "
        "first candidate must have passed prefilter and both sat solves before twin was patched"
    )


# ---------------------------------------------------------------------------
# synthesize_pair: SAT + UNSAT certified pair
# ---------------------------------------------------------------------------

def test_synthesize_pair_returns_tuple():
    sat_dict, unsat_dict = synthesize_pair(target_tau=2, seed=0)
    assert isinstance(sat_dict, dict)
    assert isinstance(unsat_dict, dict)


def test_synthesize_pair_sat_flag():
    sat_dict, unsat_dict = synthesize_pair(target_tau=2, seed=0)
    assert sat_dict["sat"] is True
    assert unsat_dict["sat"] is False


def test_synthesize_pair_unsat_fields():
    _sat, unsat_dict = synthesize_pair(target_tau=2, seed=0)
    assert unsat_dict["Vertex_cover"] is None
    assert unsat_dict["sat_certificate"] is None
    assert isinstance(unsat_dict["unsat_certificate"], dict)
    assert unsat_dict["unsat_certificate"]["type"] == "matching"


def test_synthesize_pair_unsat_validates():
    _sat, unsat_dict = synthesize_pair(target_tau=2, seed=0)
    CertifiedBipartiteVertexCoverSpec.model_validate(unsat_dict)


def test_synthesize_pair_unsat_k_is_tau_minus_one():
    _sat, unsat_dict = synthesize_pair(target_tau=2, seed=0)
    assert unsat_dict["k"] == unsat_dict["tau"] - 1


# ---------------------------------------------------------------------------
# Seeded reproducibility and RNG isolation
# ---------------------------------------------------------------------------

def test_seeded_reproducibility():
    spec1 = synthesize(target_tau=2, seed=42)
    spec2 = synthesize(target_tau=2, seed=42)
    assert spec1 == spec2


def test_does_not_mutate_global_rng():
    state_before = random.getstate()
    synthesize(target_tau=2, seed=42)
    state_after = random.getstate()
    assert state_before == state_after


# ---------------------------------------------------------------------------
# Argument validation
# ---------------------------------------------------------------------------

def test_raises_on_target_tau_zero():
    with pytest.raises(ValueError, match="target_tau"):
        synthesize(target_tau=0)


def test_raises_on_target_tau_bool():
    with pytest.raises(TypeError, match="target_tau"):
        synthesize(target_tau=True)


def test_raises_on_target_tau_float():
    with pytest.raises(TypeError, match="target_tau"):
        synthesize(target_tau=2.0)  # type: ignore[arg-type]  # intentional float in TypeError test


def test_raises_on_max_retries_zero():
    with pytest.raises(ValueError, match="max_retries"):
        synthesize(target_tau=2, max_retries=0)


def test_raises_on_max_retries_bool():
    with pytest.raises(TypeError, match="max_retries"):
        synthesize(target_tau=2, max_retries=True)


# ---------------------------------------------------------------------------
# Budget exhaustion
# ---------------------------------------------------------------------------

def test_budget_exhaustion_raises_runtime_error(monkeypatch):
    import generators.bipartite_vertex_cover.backward_synthesizer as mod
    monkeypatch.setattr(mod, "prefilter", lambda spec: False)
    with pytest.raises(RuntimeError):
        synthesize(target_tau=2, max_retries=5, seed=0)


def test_unique_cover_flag_produces_unique_min_vertex_cover():
    spec = synthesize(target_tau=3, seed=42, unique_cover=True)
    CertifiedBipartiteVertexCoverSpec.model_validate(spec)
    assert spec["tau"] == 3
    assert len(spec["vertices"]) == 7
    assert count_min_vertex_covers(spec) == 1


def test_unique_cover_rejects_non_bool():
    with pytest.raises(TypeError, match="unique_cover"):
        synthesize(target_tau=2, unique_cover=1)  # type: ignore[arg-type]
