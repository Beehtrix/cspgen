"""
Integration tests for generators/critical_path_scheduling/backward_synthesizer.py.

Verifies the generator round-trip: certified output has correct critical_path_length,
critical_path, ordering, certificates, and no residual target_ keys. Also verifies
the UNSAT twin deadline and gate chain pass. Infeasible targets return None.
"""

import pytest

from generators.critical_path_scheduling.backward_synthesizer import (
    synthesize,
    synthesize_pair,
)
from theories.critical_path_scheduling.solver import CriticalPathTheory
from verifiers.gates import run_gates

_THEORY = CriticalPathTheory()


# ---------------------------------------------------------------------------
# Round-trip: certified fields present and correct
# ---------------------------------------------------------------------------

def test_round_trip_certified_fields_present():
    certified = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=0)
    assert certified is not None
    for field in ("critical_path_length", "critical_path", "Order", "sat_certificate", "unsat_certificate", "sat"):
        assert field in certified, f"missing field: {field}"


def test_round_trip_critical_path_length_in_target_range():
    certified = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=0)
    assert certified is not None
    assert 4 <= certified["critical_path_length"] <= 8


def test_round_trip_deadline_equals_critical_path_length():
    # SAT twin always has deadline = CP(G,w) - tightest feasible
    certified = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=0)
    assert certified is not None
    assert certified["deadline"] == certified["critical_path_length"]


def test_round_trip_critical_path_covers_entities():
    certified = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=0)
    assert certified is not None
    assert isinstance(certified["critical_path"], list)
    assert len(certified["critical_path"]) >= 1
    entity_set = set(certified["entities"])
    for v in certified["critical_path"]:
        assert v in entity_set, f"critical_path vertex {v!r} not in entities"


def test_round_trip_ordering_covers_all_entities():
    certified = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=0)
    assert certified is not None
    assert sorted(certified["Order"]) == sorted(certified["entities"])


def test_round_trip_ordering_satisfies_dependencies():
    certified = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=2)
    assert certified is not None
    pos = {v: i for i, v in enumerate(certified["Order"])}
    for a, b in certified["dependencies"]:
        assert pos[a] < pos[b], f"dependency {a}->{b} violated in ordering"


def test_round_trip_sat_certificate():
    certified = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=0)
    assert certified is not None
    sc = certified["sat_certificate"]
    assert isinstance(sc, dict)
    assert sc["type"] == "schedule"
    assert isinstance(sc["schedule"], dict)
    assert set(sc["schedule"].keys()) == set(certified["entities"])
    assert all(t >= 0 for t in sc["schedule"].values())
    assert sc["makespan"] == certified["critical_path_length"]


def test_round_trip_unsat_certificate_absent_on_sat():
    certified = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=0)
    assert certified is not None
    assert certified["unsat_certificate"] is None


def test_round_trip_no_target_keys():
    certified = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=0)
    assert certified is not None
    assert not any(k.startswith("target_") for k in certified), (
        f"residual target_ keys: {[k for k in certified if k.startswith('target_')]}"
    )


# ---------------------------------------------------------------------------
# UNSAT twin: deadline = critical_path_length - 1
# ---------------------------------------------------------------------------

def test_unsat_twin_deadline():
    certified = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=1)
    assert certified is not None
    twin = _THEORY.make_twin(certified)
    assert twin["deadline"] == certified["critical_path_length"] - 1


def test_unsat_twin_is_unsat():
    certified = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=1)
    assert certified is not None
    twin = _THEORY.make_twin(certified)
    result = _THEORY.solve(twin)
    assert result.sat is False
    assert result.formal_record["unsat_certificate"]["type"] == "deadline_exceeded"


# ---------------------------------------------------------------------------
# Gate chain passes on certified output
# ---------------------------------------------------------------------------

def test_gate_chain_passes_on_certified_output():
    certified = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=0)
    assert certified is not None
    result_sat = _THEORY.solve(certified)
    twin = _THEORY.make_twin(certified)
    result_unsat = _THEORY.solve(twin)
    gate_result = run_gates(certified, result_sat, result_unsat)
    assert gate_result.passed is True
    assert gate_result.gate is None


def test_gate_chain_passes_different_seed():
    certified = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=3)
    assert certified is not None
    result_sat = _THEORY.solve(certified)
    twin = _THEORY.make_twin(certified)
    result_unsat = _THEORY.solve(twin)
    gate_result = run_gates(certified, result_sat, result_unsat)
    assert gate_result.passed is True


def test_polarity_guard_rejects_candidate_when_twin_returns_sat(monkeypatch):
    import generators.critical_path_scheduling.backward_synthesizer as mod
    from theories.base import SolveResult

    real_solve = mod._THEORY.solve
    call_count = {"n": 0}

    def patched_solve(spec):
        call_count["n"] += 1
        if call_count["n"] == 1:
            return real_solve(spec)
        return SolveResult(sat=True, formal_record={}, model={})

    monkeypatch.setattr(mod._THEORY, "solve", patched_solve)
    result = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, budget=1, seed=0)
    assert call_count["n"] >= 2, (
        "patched solve was called fewer than 2 times -- polarity guard code path not reached; "
        "first candidate may not have passed prefilter/CP range with budget=1 and seed=0"
    )
    assert result is None


# ---------------------------------------------------------------------------
# Infeasible target returns None
# ---------------------------------------------------------------------------

def test_infeasible_critical_path_unreachable():
    # n=3 with duration_range (1,5): max CP = 3*5=15; target 100 is impossible
    result = synthesize(target_n=3, target_critical_path_min=100, target_critical_path_max=100, budget=30)
    assert result is None


def test_infeasible_critical_path_range_too_tight():
    # n=1 with target_critical_path_min=50: single-node max CP = 5; 50 is impossible
    result = synthesize(target_n=1, target_critical_path_min=50, target_critical_path_max=50, budget=20)
    assert result is None


# ---------------------------------------------------------------------------
# Argument validation
# ---------------------------------------------------------------------------

def test_raises_on_target_n_zero():
    with pytest.raises(ValueError, match="target_n"):
        synthesize(target_n=0, target_critical_path_min=2, target_critical_path_max=5)


def test_raises_on_critical_path_min_below_two():
    with pytest.raises(ValueError, match="target_critical_path_min"):
        synthesize(target_n=3, target_critical_path_min=1, target_critical_path_max=5)


def test_raises_on_critical_path_max_below_critical_path_min():
    with pytest.raises(ValueError, match="target_critical_path_max"):
        synthesize(target_n=3, target_critical_path_min=5, target_critical_path_max=4)


def test_raises_on_budget_zero():
    with pytest.raises(ValueError, match="budget"):
        synthesize(target_n=3, target_critical_path_min=2, target_critical_path_max=5, budget=0)


def test_raises_on_duration_range_inverted():
    with pytest.raises(ValueError, match="duration_range"):
        synthesize(target_n=3, target_critical_path_min=3, target_critical_path_max=6, duration_range=(5, 2))


def test_raises_on_duration_range_single_element():
    with pytest.raises(ValueError, match="duration_range"):
        synthesize(target_n=3, target_critical_path_min=3, target_critical_path_max=6, duration_range=(3,))


def test_raises_on_duration_range_min_zero():
    with pytest.raises(ValueError, match="duration_range"):
        synthesize(target_n=3, target_critical_path_min=3, target_critical_path_max=6, duration_range=(0, 5))


def test_raises_on_target_n_bool():
    with pytest.raises(TypeError, match="target_n"):
        synthesize(target_n=True, target_critical_path_min=3, target_critical_path_max=6)


def test_raises_on_budget_bool():
    with pytest.raises(TypeError, match="budget"):
        synthesize(target_n=3, target_critical_path_min=3, target_critical_path_max=6, budget=True)


def test_raises_on_target_n_float():
    with pytest.raises(TypeError, match="target_n"):
        synthesize(target_n=2.5, target_critical_path_min=3, target_critical_path_max=6)  # type: ignore[arg-type]  # intentional wrong-type in TypeError test


def test_raises_on_duration_range_scalar():
    with pytest.raises(ValueError, match="duration_range"):
        synthesize(target_n=3, target_critical_path_min=3, target_critical_path_max=6, duration_range=5)  # type: ignore[arg-type]  # intentional wrong-type in TypeError test


def test_raises_on_duration_range_bool_element():
    with pytest.raises(TypeError, match="duration_range"):
        synthesize(target_n=3, target_critical_path_min=3, target_critical_path_max=6, duration_range=(True, 5))


def test_generator_seeded_reproducibility():
    spec1 = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=42)
    spec2 = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=42)
    assert spec1 == spec2


def test_generator_does_not_mutate_global_rng():
    import random
    state_before = random.getstate()
    synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=42)
    state_after = random.getstate()
    assert state_before == state_after


def test_generator_emits_explicit_canonical_semantics():
    expected = {
        "dependency_direction": "finish_to_start",
        "deadline_inclusive": True,
        "unlimited_parallelism": True,
    }
    sat_single = synthesize(target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=42)
    assert sat_single is not None
    assert sat_single["semantics"] == expected

    sat_spec, unsat_spec = synthesize_pair(
        target_n=4, target_critical_path_min=4, target_critical_path_max=8, seed=42
    )
    assert sat_spec["semantics"] == expected
    assert unsat_spec["semantics"] == expected
