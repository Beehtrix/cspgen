"""
Gate chain integration tests for temporal_clause_logic theory (T3.2).

Exercises run_gates() against SAT/UNSAT twin pairs. T3.2 has
has_scalar_bound()=False so Gate 3 is skipped -- run_gates returns
GateResult(passed=True, gate=None, signal=None) after replay validation.
"""

from __future__ import annotations

import copy
from typing import Any

import pytest

from theories.base import SolveResult, SpecContractError
from theories.temporal_clause_logic.solver import TemporalClauseLogicTheory
from verifiers.gates import run_gates

_THEORY = TemporalClauseLogicTheory()


def test_full_gate_chain(temporal_pin_3_h1: dict[str, Any]) -> None:
    result_sat = _THEORY.solve(temporal_pin_3_h1)
    result_unsat = _THEORY.solve(_THEORY.make_twin(temporal_pin_3_h1))

    assert result_sat.sat is True
    assert result_sat.model is not None
    assert result_sat.model["Model"] == {
        "a": [True, False],
        "b": [True, True],
        "c": [False, True],
    }
    assert result_unsat.sat is False
    assert len(result_unsat.formal_record["contradiction_scc"]) >= 2
    assert _THEORY.has_scalar_bound() is False

    gate_result = run_gates(temporal_pin_3_h1, result_sat, result_unsat)
    assert gate_result.passed is True
    assert gate_result.gate is None
    assert gate_result.signal is None


def test_gate3_skipped_does_not_call_make_unconstrained(
    temporal_pin_3_h1: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result_sat = _THEORY.solve(temporal_pin_3_h1)
    result_unsat = _THEORY.solve(_THEORY.make_twin(temporal_pin_3_h1))

    def _fail_make_unconstrained(self: TemporalClauseLogicTheory, spec: dict[str, Any]) -> dict[str, Any]:
        raise AssertionError("Gate 3 should be skipped")

    monkeypatch.setattr(TemporalClauseLogicTheory, "make_unconstrained", _fail_make_unconstrained)

    gate_result = run_gates(temporal_pin_3_h1, result_sat, result_unsat)
    assert gate_result.passed is True
    assert gate_result.gate is None


def test_gate1_sat_twin_unsat(temporal_pin_3_h1: dict[str, Any]) -> None:
    result_unsat = _THEORY.solve(_THEORY.make_twin(temporal_pin_3_h1))

    gate_result = run_gates(temporal_pin_3_h1, result_unsat, result_unsat)
    assert gate_result.passed is False
    assert gate_result.gate == 1


def test_gate2_unsat_twin_sat(temporal_pin_3_h1: dict[str, Any]) -> None:
    result_sat = _THEORY.solve(temporal_pin_3_h1)

    gate_result = run_gates(temporal_pin_3_h1, result_sat, result_sat)
    assert gate_result.passed is False
    assert gate_result.gate == 2


def test_witness_rejected(
    temporal_pin_3_h1: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result_sat = _THEORY.solve(temporal_pin_3_h1)
    result_unsat = _THEORY.solve(_THEORY.make_twin(temporal_pin_3_h1))

    monkeypatch.setattr(
        TemporalClauseLogicTheory,
        "validate_witness",
        lambda self, spec, model: False,
    )

    with pytest.raises(RuntimeError, match="replay validation"):
        run_gates(temporal_pin_3_h1, result_sat, result_unsat)


def test_sat_result_with_none_model_raises(temporal_pin_3_h1: dict[str, Any]) -> None:
    result_unsat = _THEORY.solve(_THEORY.make_twin(temporal_pin_3_h1))
    bad_sat = SolveResult(sat=True, model=None, formal_record={})

    with pytest.raises(RuntimeError, match="model is None"):
        run_gates(temporal_pin_3_h1, bad_sat, result_unsat)


@pytest.mark.parametrize("missing_field", ["theory", "propositions", "horizon", "clauses"])
def test_pregate_invalid_spec_missing_fields(
    temporal_pin_3_h1: dict[str, Any],
    missing_field: str,
) -> None:
    bad_spec = copy.deepcopy(temporal_pin_3_h1)
    bad_spec.pop(missing_field)
    dummy = SolveResult(sat=True, model={}, formal_record={})

    with pytest.raises(SpecContractError):
        run_gates(bad_spec, dummy, dummy)
