"""Unit tests for theories/temporal_clause_logic/valid_state.py."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from theories.temporal_clause_logic.solver import TemporalClauseLogicTheory
from theories.temporal_clause_logic.valid_state import valid_state, validate_semantics


def test_valid_state_always_true(temporal_pin_3_h1: dict) -> None:
    theory = TemporalClauseLogicTheory()
    assert valid_state(temporal_pin_3_h1, {}) is True
    assert valid_state(temporal_pin_3_h1, {"a": [True, False]}) is True
    assert valid_state(temporal_pin_3_h1, None) is True  # type: ignore[arg-type]
    assert theory.valid_state(temporal_pin_3_h1, {}) is True
    assert theory.valid_state(temporal_pin_3_h1, {"x": 1}) is True


def test_validate_semantics_accepts_absent_and_canonical(
    temporal_pin_3_h1: dict,
) -> None:
    # Backwards-compatible when 'semantics' is absent
    validate_semantics(temporal_pin_3_h1)

    # Empty or partial canonical semantics dict passes
    validate_semantics({**temporal_pin_3_h1, "semantics": {}})
    validate_semantics({**temporal_pin_3_h1, "semantics": {"horizon_steps_inclusive": True}})

    # Full canonical semantics dict passes
    full = copy.deepcopy(temporal_pin_3_h1)
    full["semantics"] = {
        "horizon_steps_inclusive": True,
        "stepless_quantification": "forall_steps_0_to_horizon",
        "implication_direction": "ante_implies_cons",
    }
    validate_semantics(full)


@pytest.mark.parametrize(
    "bad_semantics",
    [
        None,
        "canonical",
        [],
        {"unknown_flag": True},
        {"horizon_steps_inclusive": False},
        {"horizon_steps_inclusive": 1},
        {"horizon_steps_inclusive": "true"},
        {"stepless_quantification": "exists_step"},
        {"stepless_quantification": 1},
        {"stepless_quantification": None},
        {"implication_direction": "cons_implies_ante"},
        {"implication_direction": 1},
        {"implication_direction": True},
    ],
)
def test_validate_semantics_rejects_invalid_values(
    temporal_pin_3_h1: dict, bad_semantics: Any
) -> None:
    with pytest.raises(ValueError, match="semantics"):
        validate_semantics({**temporal_pin_3_h1, "semantics": bad_semantics})


def test_validate_semantics_rejects_non_dict_spec() -> None:
    with pytest.raises(ValueError, match="dict"):
        validate_semantics("not_a_dict")  # type: ignore[arg-type]
