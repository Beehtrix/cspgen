"""
Unit tests for theories/step_precedence/valid_state.py.

step_precedence has no positional state: no banks, no escort, no start/goal.
valid_state() is a no-op that satisfies the TheoryBase interface.
These tests confirm it returns True unconditionally and does not inspect
any field of spec or state.
"""


from theories.step_precedence.valid_state import valid_state


def test_returns_true_for_regression_spec(regression_spec):
    assert valid_state(regression_spec, {}) is True


def test_returns_true_for_empty_spec():
    assert valid_state({}, {}) is True


def test_does_not_inspect_state(regression_spec):
    # state with keys that have no meaning in this theory
    assert valid_state(regression_spec, {"bank": "L", "position": 3}) is True


def test_does_not_inspect_spec():
    # spec with no step_precedence fields at all
    assert valid_state({"theory": "step_precedence"}, {}) is True
