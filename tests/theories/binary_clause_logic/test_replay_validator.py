"""Unit tests for theories/binary_clause_logic/replay_validator.py."""

import copy

from theories.binary_clause_logic.replay_validator import replay_validator
from theories.binary_clause_logic.solver import BinaryClauseLogicTheory

_THEORY = BinaryClauseLogicTheory()

_SPEC = {
    "theory": "binary_clause_logic",
    "propositions": ["north_gate_breached", "alarm_silent", "south_gate_breached"],
    "clauses": [
        {
            "type": "disjunction",
            "literals": [
                {"var": "north_gate_breached", "negated": False},
                {"var": "south_gate_breached", "negated": False},
            ],
        },
        {
            "type": "implication",
            "ante": {"var": "north_gate_breached", "negated": False},
            "cons": {"var": "alarm_silent", "negated": True},
        },
        {"type": "assertion", "lit": {"var": "alarm_silent", "negated": False}},
    ],
}

_RESULT = _THEORY.solve(_SPEC)
assert _RESULT.model is not None
_MODEL: dict = _RESULT.model


def test_accepts_genuine_solver_model():
    assert replay_validator(_SPEC, _MODEL) is True


def test_rejects_missing_proposition():
    model = copy.deepcopy(_MODEL)
    del model["Model"]["north_gate_breached"]
    assert replay_validator(_SPEC, model) is False


def test_rejects_extra_key_in_assignment():
    model = copy.deepcopy(_MODEL)
    model["Model"]["unexpected_key"] = True
    assert replay_validator(_SPEC, model) is False


def test_rejects_wrong_bool_for_forced_variable():
    model = {"Model": {**_MODEL["Model"], "alarm_silent": False}}
    assert replay_validator(_SPEC, model) is False


def test_rejects_implication_violated():
    spec = {
        "propositions": ["A", "B"],
        "clauses": [
            {
                "type": "implication",
                "ante": {"var": "A", "negated": False},
                "cons": {"var": "B", "negated": False},
            }
        ],
    }
    assert replay_validator(spec, {"Model": {"A": True, "B": False}}) is False


def test_accepts_implication_with_false_antecedent():
    spec = {
        "propositions": ["A", "B"],
        "clauses": [
            {
                "type": "implication",
                "ante": {"var": "A", "negated": False},
                "cons": {"var": "B", "negated": False},
            }
        ],
    }
    assert replay_validator(spec, {"Model": {"A": False, "B": False}}) is True


def test_rejects_disjunction_violated():
    spec = {
        "propositions": ["A", "B"],
        "clauses": [
            {
                "type": "disjunction",
                "literals": [
                    {"var": "A", "negated": False},
                    {"var": "B", "negated": False},
                ],
            }
        ],
    }
    assert replay_validator(spec, {"Model": {"A": False, "B": False}}) is False


def test_rejects_model_with_none_assignment():
    assert replay_validator(_SPEC, {"Model": None}) is False


def test_rejects_non_bool_values():
    model = {
        "Model": {
            "north_gate_breached": "True",
            "alarm_silent": True,
            "south_gate_breached": True,
        }
    }
    assert replay_validator(_SPEC, model) is False


def test_rejects_assertion_violated():
    spec = {
        "propositions": ["A"],
        "clauses": [
            {"type": "assertion", "lit": {"var": "A", "negated": False}}
        ],
    }
    assert replay_validator(spec, {"Model": {"A": False}}) is False
