"""
Unit tests for theories/critical_path_scheduling/replay_validator.py.

Verifies that replay_validator accepts correct SAT witnesses and rejects
every invalid witness type. Independent correctness check on the solver:
if replay_validator returns False on a model the solver called SAT, that
is a solver error.
"""

import pytest

from theories.critical_path_scheduling.replay_validator import replay_validator
from theories.critical_path_scheduling.solver import CriticalPathTheory

_THEORY = CriticalPathTheory()

_CHAIN_3 = {
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"]],
    "durations": {"A": 3, "B": 4, "C": 2},
    "deadline": 9,
}

_DIAMOND = {
    "entities": ["A", "B", "C", "D"],
    "dependencies": [["A", "B"], ["A", "C"], ["B", "D"], ["C", "D"]],
    "durations": {"A": 1, "B": 5, "C": 1, "D": 1},
    "deadline": 7,
}


# ---------------------------------------------------------------------------
# Accepts
# ---------------------------------------------------------------------------

def test_accepts_solver_witness_regression_pin(regression_spec):
    result = _THEORY.solve(regression_spec)
    assert result.sat is True
    assert result.model is not None
    assert replay_validator(regression_spec, result.model) is True


def test_accepts_solver_witness_chain():
    result = _THEORY.solve(_CHAIN_3)
    assert result.sat is True
    assert result.model is not None
    assert replay_validator(_CHAIN_3, result.model) is True


def test_accepts_solver_witness_diamond():
    result = _THEORY.solve(_DIAMOND)
    assert result.sat is True
    assert result.model is not None
    assert replay_validator(_DIAMOND, result.model) is True


def test_accepts_explicit_valid_model():
    assert replay_validator(
        _CHAIN_3,
        {"Order": ["A", "B", "C"], "critical_path": ["A", "B", "C"], "critical_path_length": 9},
    ) is True


def test_accepts_transitive_closure_critical_path():
    # A->B->C with TC edge A->C; critical_path=[A,C] is reachable via TC
    spec = {
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "B"], ["B", "C"], ["A", "C"]],
        "durations": {"A": 3, "B": 4, "C": 2},
        "deadline": 9,
    }
    assert replay_validator(
        spec,
        {"Order": ["A", "B", "C"], "critical_path": ["A", "B", "C"], "critical_path_length": 9},
    ) is True


def test_accepts_single_step():
    spec = {
        "entities": ["V"],
        "dependencies": [],
        "durations": {"V": 3},
        "deadline": 3,
    }
    assert replay_validator(
        spec,
        {"Order": ["V"], "critical_path": ["V"], "critical_path_length": 3},
    ) is True


# ---------------------------------------------------------------------------
# Rejects - ordering failures
# ---------------------------------------------------------------------------

def test_rejects_ordering_missing_entity():
    assert replay_validator(
        _CHAIN_3,
        {"Order": ["A", "B"], "critical_path": ["A", "B", "C"], "critical_path_length": 9},
    ) is False


def test_rejects_ordering_extra_entity():
    assert replay_validator(
        _CHAIN_3,
        {"Order": ["A", "B", "C", "D"], "critical_path": ["A", "B", "C"], "critical_path_length": 9},
    ) is False


def test_rejects_ordering_violated_dependency():
    assert replay_validator(
        _CHAIN_3,
        {"Order": ["B", "A", "C"], "critical_path": ["A", "B", "C"], "critical_path_length": 9},
    ) is False


def test_rejects_ordering_duplicate():
    assert replay_validator(
        _CHAIN_3,
        {"Order": ["A", "A", "C"], "critical_path": ["A", "B", "C"], "critical_path_length": 9},
    ) is False


# ---------------------------------------------------------------------------
# Rejects - critical_path failures
# ---------------------------------------------------------------------------

def test_rejects_critical_path_nonexistent_edge():
    # B->A is not a valid edge (only A->B, B->C exist)
    assert replay_validator(
        _CHAIN_3,
        {"Order": ["A", "B", "C"], "critical_path": ["B", "A", "C"], "critical_path_length": 9},
    ) is False


def test_rejects_critical_path_none():
    assert replay_validator(
        _CHAIN_3,
        {"Order": ["A", "B", "C"], "critical_path": None, "critical_path_length": 9},
    ) is False


def test_rejects_critical_path_length_none():
    assert replay_validator(
        _CHAIN_3,
        {"Order": ["A", "B", "C"], "critical_path": ["A", "B", "C"], "critical_path_length": None},
    ) is False


# ---------------------------------------------------------------------------
# Rejects - critical_path_length mismatch
# ---------------------------------------------------------------------------

def test_rejects_critical_path_length_wrong_sum():
    # Sum of A:3+B:4+C:2 = 9, but critical_path_length claims 8
    assert replay_validator(
        _CHAIN_3,
        {"Order": ["A", "B", "C"], "critical_path": ["A", "B", "C"], "critical_path_length": 8},
    ) is False


def test_rejects_critical_path_length_inflated():
    assert replay_validator(
        _CHAIN_3,
        {"Order": ["A", "B", "C"], "critical_path": ["A", "B", "C"], "critical_path_length": 10},
    ) is False


# ---------------------------------------------------------------------------
# Rejects - deadline exceeded
# ---------------------------------------------------------------------------

def test_rejects_critical_path_length_exceeds_deadline():
    # critical_path_length=9 is correct, but deadline=8 - this is not a valid SAT witness
    spec = {**_CHAIN_3, "deadline": 8}
    assert replay_validator(
        spec,
        {"Order": ["A", "B", "C"], "critical_path": ["A", "B", "C"], "critical_path_length": 9},
    ) is False


def test_accepts_critical_path_length_equals_deadline():
    # Non-strict: critical_path_length == deadline is SAT
    assert replay_validator(
        _CHAIN_3,
        {"Order": ["A", "B", "C"], "critical_path": ["A", "B", "C"], "critical_path_length": 9},
    ) is True


# ---------------------------------------------------------------------------
# Malformed input - raises
# ---------------------------------------------------------------------------

def test_missing_spec_key_raises():
    with pytest.raises(KeyError):
        replay_validator(
            {"entities": ["A"], "dependencies": [], "durations": {"A": 1}},
            {"Order": ["A"], "critical_path": ["A"], "critical_path_length": 1},
        )


# --- tamper lambda pattern ---------------------------------------------------

@pytest.fixture(scope="module")  # solver runs once for the full parametrize grid
def pristine_model():
    result = _THEORY.solve(_CHAIN_3)
    assert result.model is not None
    return result.model


@pytest.mark.parametrize("tamper_fn, label", [
    (lambda m: dict(m, critical_path_length=m["critical_path_length"] + 1), "inflate_critical_path_length"),
    (lambda m: dict(m, critical_path_length=m["critical_path_length"] - 1), "deflate_critical_path_length"),
    (lambda m: dict(m, Order=list(reversed(m["Order"]))), "reversed_order"),
])
def test_replay_validator_tampered(pristine_model, tamper_fn, label):
    tampered = tamper_fn(pristine_model)
    assert not replay_validator(_CHAIN_3, tampered), f"{label} should be rejected"


@pytest.mark.parametrize(
    "bad_model",
    [
        None,
        "not-a-dict",
        {"Order": [[]], "critical_path": ["A", "B", "C"], "critical_path_length": 9},
        {"Order": ["A", "B", "C"], "critical_path": [], "critical_path_length": 0},
        {"Order": ["A", "B", "C"], "critical_path": [[]], "critical_path_length": 9},
        {"Order": ["A", "B", "C"], "critical_path": ["A", "B", "A"], "critical_path_length": 10},
        {"Order": ["A", "B", "C"], "critical_path": ["A", "B", "C"], "critical_path_length": True},
    ],
)
def test_replay_validator_malformed_model_returns_false(bad_model):
    assert replay_validator(_CHAIN_3, bad_model) is False


def test_replay_validator_rejects_contradictory_semantics():
    model = {"Order": ["A", "B", "C"], "critical_path": ["A", "B", "C"], "critical_path_length": 9}
    with pytest.raises(ValueError, match="semantics"):
        replay_validator({**_CHAIN_3, "semantics": {"deadline_inclusive": False}}, model)
