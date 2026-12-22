"""
Unit tests for theories/critical_path_scheduling/valid_state.py.

critical_path_scheduling has no positional state: no banks, no escort, no start/goal.
valid_state() is a no-op that satisfies the TheoryBase interface.
These tests confirm it returns True unconditionally and does not inspect
any field of spec or state.
"""


from theories.critical_path_scheduling.valid_state import valid_state


def test_returns_true_for_regression_spec(regression_spec):
    assert valid_state(regression_spec, {}) is True


def test_returns_true_for_empty_spec():
    assert valid_state({}, {}) is True


def test_does_not_inspect_state(regression_spec):
    assert valid_state(regression_spec, {"bank": "L", "position": 3}) is True


def test_does_not_inspect_spec():
    assert valid_state({"theory": "critical_path_scheduling"}, {}) is True
