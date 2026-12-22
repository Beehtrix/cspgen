"""Unit tests for theories/binary_clause_logic/prefilter.py - TC1 structural checks."""

from theories.binary_clause_logic.prefilter import prefilter


def test_acyclic_implication_chain():
    spec = {
        "propositions": ["A", "B", "C"],
        "clauses": [
            {"type": "implication", "ante": {"var": "A", "negated": False}, "cons": {"var": "B", "negated": False}},
            {"type": "implication", "ante": {"var": "B", "negated": False}, "cons": {"var": "C", "negated": False}},
        ],
    }
    assert prefilter(spec) is True


def test_conflicting_unit_assertions():
    spec = {
        "propositions": ["A"],
        "clauses": [
            {"type": "assertion", "lit": {"var": "A", "negated": False}},
            {"type": "assertion", "lit": {"var": "A", "negated": True}},
        ],
    }
    assert prefilter(spec) is False


def test_empty_propositions_returns_false():
    assert prefilter({"propositions": [], "clauses": []}) is False


def test_empty_clauses_returns_false():
    assert prefilter({"propositions": ["A"], "clauses": []}) is False


def test_single_assertion_no_conflict():
    spec = {
        "propositions": ["A"],
        "clauses": [{"type": "assertion", "lit": {"var": "A", "negated": False}}],
    }
    assert prefilter(spec) is True


def test_no_assertions_in_clauses():
    spec = {
        "propositions": ["A", "B"],
        "clauses": [
            {"type": "disjunction", "literals": [
                {"var": "A", "negated": False},
                {"var": "B", "negated": False},
            ]},
        ],
    }
    assert prefilter(spec) is True
