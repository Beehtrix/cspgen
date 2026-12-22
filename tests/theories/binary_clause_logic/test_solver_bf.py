"""Unit tests for theories/binary_clause_logic/solver_bf.py - brute-force truth-table solver."""

import copy

from theories.binary_clause_logic.solver import BinaryClauseLogicTheory
from theories.binary_clause_logic.solver_bf import BF_CAP, solve_bf

_THEORY = BinaryClauseLogicTheory()

_SAT_SPEC = {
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

_UNSAT_SPEC = copy.deepcopy(_SAT_SPEC)
_UNSAT_SPEC["clauses"].append(  # type: ignore[attr-defined]
    {"type": "assertion", "lit": {"var": "alarm_silent", "negated": True}}
)


def test_regression_pin_sat():
    result = solve_bf(_SAT_SPEC)
    assert result is not None
    sat, assignment = result
    assert sat is True
    assert assignment is not None
    assert assignment == {
        "north_gate_breached": False,
        "alarm_silent": True,
        "south_gate_breached": True,
    }


def test_regression_pin_unsat():
    result = solve_bf(_UNSAT_SPEC)
    assert result == (False, None)


def test_above_cap_returns_none():
    spec = {
        "propositions": [f"p{i}" for i in range(BF_CAP + 1)],
        "clauses": [],
    }
    assert solve_bf(spec) is None


def test_solver_agreement_sat():
    sat_main = _THEORY.solve(_SAT_SPEC).sat
    result_bf = solve_bf(_SAT_SPEC)
    assert result_bf is not None
    sat_bf, _ = result_bf
    assert sat_main is True
    assert sat_bf is True


def test_solver_agreement_unsat():
    sat_main = _THEORY.solve(_UNSAT_SPEC).sat
    result_bf = solve_bf(_UNSAT_SPEC)
    assert result_bf is not None
    sat_bf, _ = result_bf
    assert sat_main is False
    assert sat_bf is False


def test_sat_assignment_satisfies_all_clauses():
    result_bf = solve_bf(_SAT_SPEC)
    assert result_bf is not None
    sat, assignment = result_bf
    assert sat is True
    assert assignment is not None

    def eval_lit(lit):
        return assignment[lit["var"]] != lit["negated"]

    for clause in _SAT_SPEC["clauses"]:
        t = clause["type"]  # type: ignore[index]
        if t == "disjunction":
            assert any(eval_lit(l) for l in clause["literals"])  # type: ignore[index]
        elif t == "implication":
            assert (not eval_lit(clause["ante"])) or eval_lit(clause["cons"])  # type: ignore[index]
        elif t == "assertion":
            assert eval_lit(clause["lit"])  # type: ignore[index]


def test_exactly_at_cap_is_conclusive():
    spec = {
        "propositions": [f"p{i}" for i in range(BF_CAP)],
        "clauses": [],
    }
    result = solve_bf(spec)
    assert result is not None
    sat, assignment = result
    assert sat is True
    assert assignment is not None
    assert len(assignment) == BF_CAP
