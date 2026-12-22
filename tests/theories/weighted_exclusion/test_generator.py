"""
Integration tests for generators/weighted_exclusion/backward_synthesizer.py.

Verifies the generator round-trip: certified output validates against
CertifiedWeightedExclusionSpec, fields are structurally correct, the UNSAT
twin solves UNSAT, and the gate chain passes.
"""

import random

import pytest

from generators.weighted_exclusion.backward_synthesizer import (
    synthesize,
    synthesize_pair,
)
from theories.weighted_exclusion.solver import WeightedExclusionTheory
from theories.weighted_exclusion.spec_models import (
    CertifiedWeightedExclusionSpec,
    WeightedExclusionSemantics,
)
from verifiers.gates import run_gates

_THEORY = WeightedExclusionTheory()


# ---------------------------------------------------------------------------
# Round-trip: certified fields present and correct
# ---------------------------------------------------------------------------

def test_round_trip_returns_dict():
    certified = synthesize(seed=0)
    assert isinstance(certified, dict)


def test_round_trip_certified_fields_present():
    certified = synthesize(seed=0)
    for field in (
        "theory", "entities", "conflicts", "weights", "budget", "semantics",
        "cut_weight", "sat", "cover", "bipartition", "cut_partition", "flow_dict",
        "sat_certificate", "unsat_certificate", "n", "solver_agreement",
    ):
        assert field in certified, f"missing field: {field}"
    assert certified["semantics"] == WeightedExclusionSemantics().model_dump()


def test_round_trip_theory_tag():
    certified = synthesize(seed=0)
    assert certified["theory"] == "weighted_exclusion"


def test_round_trip_sat_is_true():
    certified = synthesize(seed=0)
    assert certified["sat"] is True


def test_round_trip_unsat_certificate_is_none():
    certified = synthesize(seed=0)
    assert certified["unsat_certificate"] is None


def test_round_trip_sat_certificate_is_dict():
    certified = synthesize(seed=0)
    sc = certified["sat_certificate"]
    assert isinstance(sc, dict)
    assert sc["type"] == "min_cover"
    assert "cover" in sc
    assert "cover_weight" in sc
    assert isinstance(certified["flow_dict"], dict)
    assert len(certified["flow_dict"]) > 0


def test_round_trip_cover_weight_matches_cut_weight():
    certified = synthesize(seed=0)
    sc = certified["sat_certificate"]
    assert abs(sc["cover_weight"] - certified["cut_weight"]) < 1e-9


def test_round_trip_cover_subset_of_entities():
    certified = synthesize(seed=0)
    entity_set = set(certified["entities"])
    for v in certified["cover"]:
        assert v in entity_set, f"cover entity {v!r} not in entities"


def test_round_trip_cover_covers_all_conflicts():
    certified = synthesize(seed=0)
    cover_set = set(certified["cover"])
    for conflict in certified["conflicts"]:
        u, v = conflict[0], conflict[1]
        assert u in cover_set or v in cover_set, (
            f"conflict [{u!r}, {v!r}] not covered by cover"
        )


def test_round_trip_bipartition_covers_all_entities():
    certified = synthesize(seed=0)
    bipartition = certified["bipartition"]
    assert len(bipartition) == 2
    all_bp = set(bipartition[0]) | set(bipartition[1])
    assert all_bp == set(certified["entities"])
    assert set(bipartition[0]).isdisjoint(set(bipartition[1]))


def test_round_trip_cut_weight_lte_budget():
    certified = synthesize(seed=0)
    assert certified["cut_weight"] <= certified["budget"] + 1e-9


def test_round_trip_n_matches_entities():
    certified = synthesize(seed=0)
    assert certified["n"] == len(certified["entities"])


def test_round_trip_solver_agreement():
    certified = synthesize(seed=0)
    assert certified["solver_agreement"] == "NetworkX+BF"


# ---------------------------------------------------------------------------
# Pydantic certified model validation
# ---------------------------------------------------------------------------

def test_certified_model_validates():
    certified = synthesize(seed=0)
    CertifiedWeightedExclusionSpec.model_validate(certified)


def test_certified_model_validates_seed_7():
    certified = synthesize(seed=7)
    CertifiedWeightedExclusionSpec.model_validate(certified)


# ---------------------------------------------------------------------------
# UNSAT twin
# ---------------------------------------------------------------------------

def test_unsat_twin_budget_lt_cut_weight():
    certified = synthesize(seed=0)
    twin = _THEORY.make_twin(certified)
    assert twin["budget"] < certified["cut_weight"]


def test_unsat_twin_is_unsat():
    certified = synthesize(seed=0)
    twin = _THEORY.make_twin(certified)
    result = _THEORY.solve(twin)
    assert result.sat is False


def test_unsat_twin_cut_weight_unchanged():
    certified = synthesize(seed=0)
    twin = _THEORY.make_twin(certified)
    result = _THEORY.solve(twin)
    assert result.sat is False
    assert abs(result.formal_record["cut_weight"] - certified["cut_weight"]) < 1e-9


# ---------------------------------------------------------------------------
# Gate chain passes on certified output
# ---------------------------------------------------------------------------

def test_gate_chain_passes_on_certified_output():
    certified = synthesize(seed=0)
    result_sat = _THEORY.solve(certified)
    twin = _THEORY.make_twin(certified)
    result_unsat = _THEORY.solve(twin)
    gate_result = run_gates(certified, result_sat, result_unsat)
    assert gate_result.passed is True
    assert gate_result.gate is None


def test_gate_chain_passes_different_seed():
    certified = synthesize(seed=3)
    result_sat = _THEORY.solve(certified)
    twin = _THEORY.make_twin(certified)
    result_unsat = _THEORY.solve(twin)
    gate_result = run_gates(certified, result_sat, result_unsat)
    assert gate_result.passed is True


# ---------------------------------------------------------------------------
# Polarity guard regression
# ---------------------------------------------------------------------------

def test_polarity_guard_rejects_candidate_when_twin_returns_sat(monkeypatch):
    import generators.weighted_exclusion.backward_synthesizer as mod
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
        synthesize(max_retries=1, seed=0)
    assert call_count["n"] >= 3, (
        f"patched solve called {call_count['n']} times -- polarity guard not reached"
    )


# ---------------------------------------------------------------------------
# synthesize_pair: SAT + UNSAT certified pair
# ---------------------------------------------------------------------------

def test_synthesize_pair_returns_tuple():
    sat_dict, unsat_dict = synthesize_pair(seed=0)
    assert isinstance(sat_dict, dict)
    assert isinstance(unsat_dict, dict)


def test_synthesize_pair_sat_flag():
    sat_dict, unsat_dict = synthesize_pair(seed=0)
    assert sat_dict["sat"] is True
    assert unsat_dict["sat"] is False


def test_synthesize_pair_unsat_fields():
    _sat, unsat_dict = synthesize_pair(seed=0)
    assert unsat_dict["cover"] is None
    assert unsat_dict["sat_certificate"] is None
    assert isinstance(unsat_dict["unsat_certificate"], dict)
    assert unsat_dict["unsat_certificate"]["type"] == "min_cut"


def test_synthesize_pair_unsat_validates():
    sat_dict, unsat_dict = synthesize_pair(seed=0)
    expected_sem = WeightedExclusionSemantics().model_dump()
    assert sat_dict["semantics"] == expected_sem
    assert unsat_dict["semantics"] == expected_sem
    CertifiedWeightedExclusionSpec.model_validate(unsat_dict)


def test_synthesize_pair_unsat_budget_lt_cut_weight():
    _sat, unsat_dict = synthesize_pair(seed=0)
    assert unsat_dict["budget"] < unsat_dict["cut_weight"]


def test_synthesize_pair_unsat_has_cut_partition():
    _sat, unsat_dict = synthesize_pair(seed=0)
    assert unsat_dict["cut_partition"] is not None
    assert len(unsat_dict["cut_partition"]) == 2


def test_synthesize_pair_unsat_has_flow_dict():
    _sat, unsat_dict = synthesize_pair(seed=0)
    assert unsat_dict["flow_dict"] is not None
    assert isinstance(unsat_dict["flow_dict"], dict)
    assert len(unsat_dict["flow_dict"]) > 0


# ---------------------------------------------------------------------------
# Seeded reproducibility and RNG isolation
# ---------------------------------------------------------------------------

def test_seeded_reproducibility():
    spec1 = synthesize(seed=42)
    spec2 = synthesize(seed=42)
    assert spec1 == spec2


def test_does_not_mutate_global_rng():
    state_before = random.getstate()
    synthesize(seed=42)
    state_after = random.getstate()
    assert state_before == state_after


# ---------------------------------------------------------------------------
# Argument validation
# ---------------------------------------------------------------------------

def test_raises_on_max_retries_zero():
    with pytest.raises(ValueError, match="max_retries"):
        synthesize(max_retries=0)


def test_raises_on_max_retries_bool():
    with pytest.raises(TypeError, match="max_retries"):
        synthesize(max_retries=True)


def test_raises_on_target_cut_weight_zero():
    with pytest.raises(ValueError, match="target_cut_weight"):
        synthesize(target_cut_weight=0)


def test_raises_on_target_cut_weight_bool():
    with pytest.raises(TypeError, match="target_cut_weight"):
        synthesize(target_cut_weight=True)


@pytest.mark.parametrize("bad_target", [float("nan"), float("inf"), float("-inf")])
def test_raises_on_target_cut_weight_nonfinite(bad_target: float):
    with pytest.raises(ValueError, match="target_cut_weight"):
        synthesize(target_cut_weight=bad_target)


# ---------------------------------------------------------------------------
# Budget exhaustion
# ---------------------------------------------------------------------------

def test_budget_exhaustion_raises_runtime_error(monkeypatch):
    import generators.weighted_exclusion.backward_synthesizer as mod
    monkeypatch.setattr(mod, "prefilter", lambda spec: False)
    with pytest.raises(RuntimeError):
        synthesize(max_retries=5, seed=0)
