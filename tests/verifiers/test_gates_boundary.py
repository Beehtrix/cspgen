"""
Boundary validation tests for verifiers/gates.py.

Phase 1 (framework boundary): raises SpecContractError when 'theory' is missing.
Phase 2 (theory boundary): raises SpecContractError when theory-required fields are missing.
Pre-gate: returns GateResult(gate=0) when boundary conditions are violated.
"""

import pytest

from theories.base import SolveResult, SpecContractError
from verifiers.gates import run_gates

_DUMMY_SAT = SolveResult(sat=True, model={}, formal_record={})
_DUMMY_UNSAT = SolveResult(sat=False, model=None, formal_record={})

_VALID_SPEC = {
    "theory": "pair_exclusion",
    "objects": ["E", "A", "B"],
    "escort": "E",
    "capacity": 1,
    "start": {"E": "L", "A": "L", "B": "L"},
    "goal":  {"E": "R", "A": "R", "B": "R"},
    "predation": [["A", "B"]],
}


def _spec_without(*keys):
    return {k: v for k, v in _VALID_SPEC.items() if k not in keys}


def test_missing_theory_raises():
    with pytest.raises(SpecContractError, match="theory"):
        run_gates(_spec_without("theory"), _DUMMY_SAT, _DUMMY_UNSAT)


def test_missing_domain_field_raises():
    spec = _spec_without("objects")
    with pytest.raises(SpecContractError, match="objects"):
        run_gates(spec, _DUMMY_SAT, _DUMMY_UNSAT)


def test_invalid_start_state_returns_gate0():
    # Escort on L, A and B both on R unattended - predation rule fires, start is invalid.
    spec = {
        **_VALID_SPEC,
        "start": {"E": "L", "A": "R", "B": "R"},
    }
    result = run_gates(spec, _DUMMY_SAT, _DUMMY_UNSAT)
    assert not result.passed
    assert result.gate == 0
