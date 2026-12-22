"""Unit tests for BinaryClauseLogicTheory.equivalence_check (T3.1)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from theories.binary_clause_logic.solver import (
    BinaryClauseLogicTheory,
    equivalence_check,
)

_THEORY = BinaryClauseLogicTheory()


def _base_spec() -> dict:
    return {
        "theory": "binary_clause_logic",
        "propositions": ["A", "B", "C"],
        "clauses": [
            {
                "type": "disjunction",
                "literals": [
                    {"var": "A", "negated": False},
                    {"var": "B", "negated": False},
                ],
            },
            {
                "type": "implication",
                "ante": {"var": "A", "negated": False},
                "cons": {"var": "C", "negated": True},
            },
            {"type": "assertion", "lit": {"var": "C", "negated": False}},
        ],
    }


def test_accepts_identical_and_reordered_propositions_and_clauses() -> None:
    orig = _base_spec()
    assert _THEORY.equivalence_check(orig, copy.deepcopy(orig)) is True

    reordered = copy.deepcopy(orig)
    reordered["propositions"] = ["C", "A", "B"]
    reordered["clauses"] = list(reversed(reordered["clauses"]))
    assert _THEORY.equivalence_check(orig, reordered) is True


def test_accepts_equivalent_encodings_implication_disjunction_contrapositive_redundant() -> None:
    # A -> B  ===  not A or B  ===  not B -> not A
    imp_spec: dict[str, Any] = {
        "propositions": ["A", "B"],
        "clauses": [
            {
                "type": "implication",
                "ante": {"var": "A", "negated": False},
                "cons": {"var": "B", "negated": False},
            },
            {"type": "assertion", "lit": {"var": "A", "negated": False}},
        ],
    }
    disj_spec = {
        "propositions": ["A", "B"],
        "clauses": [
            {
                "type": "disjunction",
                "literals": [
                    {"var": "A", "negated": True},
                    {"var": "B", "negated": False},
                ],
            },
            {"type": "assertion", "lit": {"var": "A", "negated": False}},
        ],
    }
    contra_spec = {
        "propositions": ["A", "B"],
        "clauses": [
            {
                "type": "implication",
                "ante": {"var": "B", "negated": True},
                "cons": {"var": "A", "negated": True},
            },
            {"type": "assertion", "lit": {"var": "A", "negated": False}},
        ],
    }
    redundant_spec = copy.deepcopy(imp_spec)
    redundant_spec["clauses"].append(
        {"type": "assertion", "lit": {"var": "B", "negated": False}}
    )

    assert equivalence_check(imp_spec, disj_spec) is True
    assert equivalence_check(imp_spec, contra_spec) is True
    assert equivalence_check(imp_spec, redundant_spec) is True


def test_accepts_unsat_to_unsat_equivalence() -> None:
    unsat1 = {
        "propositions": ["A", "B"],
        "clauses": [
            {"type": "assertion", "lit": {"var": "A", "negated": False}},
            {"type": "assertion", "lit": {"var": "A", "negated": True}},
        ],
    }
    unsat2 = {
        "propositions": ["A", "B"],
        "clauses": [
            {"type": "assertion", "lit": {"var": "B", "negated": False}},
            {"type": "assertion", "lit": {"var": "B", "negated": True}},
        ],
    }
    assert equivalence_check(unsat1, unsat2) is True


def test_accepts_non_canonical_variable_renaming_n_le_7() -> None:
    orig = {
        "propositions": ["p", "q"],
        "clauses": [
            {"type": "assertion", "lit": {"var": "p", "negated": False}},
            {
                "type": "implication",
                "ante": {"var": "p", "negated": False},
                "cons": {"var": "q", "negated": False},
            },
        ],
    }
    renamed = {
        "propositions": ["x", "y"],
        "clauses": [
            {"type": "assertion", "lit": {"var": "y", "negated": False}},
            {
                "type": "implication",
                "ante": {"var": "y", "negated": False},
                "cons": {"var": "x", "negated": False},
            },
        ],
    }
    assert equivalence_check(orig, renamed) is True


def test_rejects_role_swapped_variables_when_name_sets_match() -> None:
    orig = {
        "propositions": ["north_gate", "south_gate"],
        "clauses": [
            {"type": "assertion", "lit": {"var": "north_gate", "negated": False}},
            {"type": "assertion", "lit": {"var": "south_gate", "negated": True}},
        ],
    }
    swapped = {
        "propositions": ["north_gate", "south_gate"],
        "clauses": [
            {"type": "assertion", "lit": {"var": "south_gate", "negated": False}},
            {"type": "assertion", "lit": {"var": "north_gate", "negated": True}},
        ],
    }
    assert equivalence_check(orig, swapped) is False


def test_rejects_under_constrained_over_constrained_flipped_and_diff_counts() -> None:
    orig = _base_spec()

    # Under-constrained: drop the unit assertion (admits extra models)
    under = copy.deepcopy(orig)
    under["clauses"] = under["clauses"][:-1]
    assert equivalence_check(orig, under) is False

    # Over-constrained: SAT vs UNSAT
    over = copy.deepcopy(orig)
    over["clauses"].append(
        {"type": "assertion", "lit": {"var": "C", "negated": True}}
    )
    assert equivalence_check(orig, over) is False

    # Flipped polarity
    flipped = copy.deepcopy(orig)
    flipped["clauses"][2] = {"type": "assertion", "lit": {"var": "C", "negated": True}}
    assert equivalence_check(orig, flipped) is False

    # Different proposition count
    fewer = {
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
    assert equivalence_check(orig, fewer) is False


def test_n_equals_8_canonical_and_non_canonical() -> None:
    props_orig = [f"p{i}" for i in range(8)]
    props_alt = [f"x{i}" for i in range(8)]
    clauses_orig = [
        {"type": "assertion", "lit": {"var": "p0", "negated": False}},
    ] + [
        {
            "type": "implication",
            "ante": {"var": f"p{i}", "negated": False},
            "cons": {"var": f"p{i + 1}", "negated": False},
        }
        for i in range(7)
    ]
    clauses_alt = [
        {"type": "assertion", "lit": {"var": "x0", "negated": False}},
    ] + [
        {
            "type": "implication",
            "ante": {"var": f"x{i}", "negated": False},
            "cons": {"var": f"x{i + 1}", "negated": False},
        }
        for i in range(7)
    ]
    spec_orig = {"propositions": props_orig, "clauses": clauses_orig}
    spec_alt = {"propositions": props_alt, "clauses": clauses_alt}

    # Non-canonical names at n=8 -> None (undecidable)
    assert equivalence_check(spec_orig, spec_alt) is None

    # Canonical names at n=8 -> True/False
    spec_canon_equiv = {"propositions": list(reversed(props_orig)), "clauses": copy.deepcopy(clauses_orig)}
    assert equivalence_check(spec_orig, spec_canon_equiv) is True

    spec_canon_diff: dict[str, Any] = copy.deepcopy(spec_orig)
    spec_canon_diff["clauses"].append(
        {"type": "assertion", "lit": {"var": "p7", "negated": True}}
    )
    assert equivalence_check(spec_orig, spec_canon_diff) is False


@pytest.mark.parametrize(
    "bad_spec",
    [
        None,
        "not_a_dict",
        123,
        [],
        {},
        {"propositions": ["A"]},
        {"clauses": [{"type": "assertion", "lit": {"var": "A", "negated": False}}]},
        {"propositions": [], "clauses": [{"type": "assertion", "lit": {"var": "A", "negated": False}}]},
        {"propositions": ["A"], "clauses": []},
        {"propositions": ["A", "A"], "clauses": [{"type": "assertion", "lit": {"var": "A", "negated": False}}]},
        {"propositions": ["\u00acA"], "clauses": [{"type": "assertion", "lit": {"var": "\u00acA", "negated": False}}]},
        {"propositions": ["A"], "clauses": [{"type": "assertion", "lit": {"var": "UNKNOWN", "negated": False}}]},
        {"propositions": ["A"], "clauses": [{"type": "assertion", "lit": {"var": "A", "negated": "false"}}]},
        {"propositions": ["A"], "clauses": [{"type": "assertion", "lit": {"var": "A", "negated": 1}}]},
        {"propositions": [["A"]], "clauses": [{"type": "assertion", "lit": {"var": "A", "negated": False}}]},
        {"propositions": ["A"], "clauses": [{"type": "assertion", "lit": {"var": ["A"], "negated": False}}]},
    ],
)
def test_malformed_specs_return_false_without_raising(bad_spec: object) -> None:
    valid = _base_spec()
    assert equivalence_check(valid, bad_spec) is False  # type: ignore[arg-type]
    assert equivalence_check(bad_spec, valid) is False  # type: ignore[arg-type]
