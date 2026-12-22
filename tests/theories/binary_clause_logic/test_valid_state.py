"""Unit tests for theories/binary_clause_logic/valid_state.py."""

from theories.binary_clause_logic.valid_state import valid_state


def test_always_true_with_empty_state():
    assert valid_state({}, {}) is True


def test_always_true_with_nonempty_state():
    assert valid_state({"propositions": ["A"]}, {"A": True}) is True


def test_always_true_with_none_state():
    assert valid_state({"propositions": ["A"]}, None) is True  # type: ignore[arg-type]
