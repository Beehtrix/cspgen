import copy

import pytest

from tests.theories.weighted_exclusion.conftest import path_spec
from theories.base import SolveResult, SpecContractError
from theories.weighted_exclusion.solver import WeightedExclusionTheory
from verifiers.gates import run_gates

_THEORY = WeightedExclusionTheory()


def test_k22_full_gate_chain(k22_unit_spec):
    result_sat = _THEORY.solve(k22_unit_spec)
    result_unsat = _THEORY.solve(_THEORY.make_twin(k22_unit_spec))
    assert result_sat.sat
    assert not result_unsat.sat
    gate = run_gates(k22_unit_spec, result_sat, result_unsat)
    assert gate.passed, f"Gate {gate.gate} failed: {gate.signal}"


def test_gate1_sat_twin_unsat(k22_unit_spec):
    result_unsat = _THEORY.solve(_THEORY.make_twin(k22_unit_spec))
    gate = run_gates(k22_unit_spec, result_unsat, result_unsat)
    assert not gate.passed and gate.gate == 1


def test_gate2_unsat_twin_sat(k22_unit_spec):
    result_sat = _THEORY.solve(k22_unit_spec)
    gate = run_gates(k22_unit_spec, result_sat, result_sat)
    assert not gate.passed and gate.gate == 2


def test_k22_weighted_full_gate_chain(k22_weighted_spec):
    result_sat = _THEORY.solve(k22_weighted_spec)
    result_unsat = _THEORY.solve(_THEORY.make_twin(k22_weighted_spec))
    assert result_sat.sat
    assert not result_unsat.sat
    gate = run_gates(k22_weighted_spec, result_sat, result_unsat)
    assert gate.passed, f"Gate {gate.gate} failed: {gate.signal}"


def test_path_full_gate_chain():
    spec = path_spec(1.0)
    result_sat = _THEORY.solve(spec)
    result_unsat = _THEORY.solve(_THEORY.make_twin(spec))
    assert result_sat.sat
    assert not result_unsat.sat
    gate = run_gates(spec, result_sat, result_unsat)
    assert gate.passed, f"Gate {gate.gate} failed: {gate.signal}"


def test_star_k1_3_full_gate_chain():
    # Star K_{1,3}: center c -> {a, b, d}; tau_w=1 (cover={c})
    spec = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c", "d"],
        "conflicts": [["c", "a"], ["c", "b"], ["c", "d"]],
        "weights": {"a": 1, "b": 1, "c": 1, "d": 1},
        "budget": 1.0,
    }
    result_sat = _THEORY.solve(spec)
    result_unsat = _THEORY.solve(_THEORY.make_twin(spec))
    assert result_sat.sat
    assert not result_unsat.sat
    gate = run_gates(spec, result_sat, result_unsat)
    assert gate.passed, f"Gate {gate.gate} failed: {gate.signal}"


def test_gate3_structural_unsat_caught(monkeypatch: pytest.MonkeyPatch, k22_unit_spec):
    result_sat = SolveResult(sat=True, model={"cover": ["a", "b"]}, formal_record={})
    result_unsat = SolveResult(sat=False, model=None, formal_record={})

    monkeypatch.setattr(
        WeightedExclusionTheory,
        "validate_witness",
        lambda self, spec, model: True,
    )
    monkeypatch.setattr(
        WeightedExclusionTheory,
        "solve",
        lambda self, spec: SolveResult(sat=False, model=None, formal_record={}),
    )

    gate = run_gates(k22_unit_spec, result_sat, result_unsat)
    assert gate.passed is False
    assert gate.gate == 3


def test_witness_rejected(monkeypatch: pytest.MonkeyPatch, k22_unit_spec):
    result_sat = _THEORY.solve(k22_unit_spec)
    result_unsat = _THEORY.solve(_THEORY.make_twin(k22_unit_spec))

    monkeypatch.setattr(
        WeightedExclusionTheory,
        "validate_witness",
        lambda self, spec, model: False,
    )

    with pytest.raises(RuntimeError, match="replay validation"):
        run_gates(k22_unit_spec, result_sat, result_unsat)


@pytest.mark.parametrize(
    "missing_field",
    ["theory", "entities", "conflicts", "weights", "budget"],
)
def test_pregate_missing_required_fields(k22_unit_spec, missing_field: str):
    bad_spec = copy.deepcopy(k22_unit_spec)
    bad_spec.pop(missing_field)
    dummy_sat = SolveResult(sat=True, model={"cover": ["a", "b"]}, formal_record={})
    dummy_unsat = SolveResult(sat=False, model=None, formal_record={})

    with pytest.raises(SpecContractError):
        run_gates(bad_spec, dummy_sat, dummy_unsat)
