"""Unit tests for theories/parallel_workflow_cover/valid_state.py.

valid_state is a stub - T2.2b has no start/goal states - and always returns True.
"""

from theories.parallel_workflow_cover.valid_state import valid_state


def test_returns_true_for_empty_inputs():
    assert valid_state({}, {}) is True


def test_returns_true_for_non_none_state():
    assert valid_state({"entities": ["A"]}, {"step": "init"}) is True


def test_returns_true_for_arbitrary_state():
    assert valid_state({}, {"foo": "bar", "baz": [1, 2, 3]}) is True


def test_returns_true_for_realistic_spec():
    spec = {
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "C"], ["B", "C"]],
        "workers": 2,
    }
    assert valid_state(spec, {"chain_cover": [["A", "C"], ["B"]]}) is True
