"""
Shared pytest fixtures for temporal_clause_logic (T3.2) tests.
"""

from __future__ import annotations

import copy

import pytest


@pytest.fixture
def temporal_pin_3_h1() -> dict:
    """Verified regression pin: unique model a:[T,F], b:[T,T], c:[F,T]."""
    return {
        "theory": "temporal_clause_logic",
        "propositions": ["a", "b", "c"],
        "horizon": 1,
        "clauses": [
            {"type": "assertion", "lit": {"var": "a", "negated": False, "step": 0}},
            {
                "type": "disjunction",
                "literals": [
                    {"var": "a", "negated": True, "step": 0},
                    {"var": "b", "negated": False, "step": 0},
                ],
            },
            {
                "type": "implication",
                "ante": {"var": "b", "negated": False, "step": 0},
                "cons": {"var": "c", "negated": True, "step": 0},
            },
            {
                "type": "implication",
                "ante": {"var": "b", "negated": False, "step": 0},
                "cons": {"var": "a", "negated": True, "step": 1},
            },
            {
                "type": "disjunction",
                "literals": [
                    {"var": "c", "negated": False, "step": 0},
                    {"var": "b", "negated": False, "step": 1},
                ],
            },
            {
                "type": "implication",
                "ante": {"var": "c", "negated": True, "step": 0},
                "cons": {"var": "c", "negated": False, "step": 1},
            },
        ],
    }


@pytest.fixture
def temporal_pin_3_h1_unsat_twin(temporal_pin_3_h1: dict) -> dict:
    """UNSAT twin of temporal_pin_3_h1 with 6-node cross-step SCC over steps [0, 1]."""
    twin = copy.deepcopy(temporal_pin_3_h1)
    twin["clauses"].append(
        {"type": "assertion", "lit": {"var": "a", "negated": False, "step": 1}}
    )
    return twin


@pytest.fixture
def stepless_spec() -> dict:
    """Spec exercising synchronous stepless expansion across horizon=2."""
    return {
        "theory": "temporal_clause_logic",
        "propositions": ["a", "b"],
        "horizon": 2,
        "clauses": [
            {"type": "assertion", "lit": {"var": "a", "negated": False}},
            {
                "type": "implication",
                "ante": {"var": "a", "negated": False},
                "cons": {"var": "b", "negated": False},
            },
        ],
    }


@pytest.fixture
def mutual_dep_spec() -> dict:
    """SAT spec with a satisfiable cross-step SCC {a(0), b(1)}."""
    return {
        "theory": "temporal_clause_logic",
        "propositions": ["a", "b"],
        "horizon": 2,
        "clauses": [
            {"type": "assertion", "lit": {"var": "a", "negated": False, "step": 0}},
            {
                "type": "implication",
                "ante": {"var": "a", "negated": False, "step": 0},
                "cons": {"var": "b", "negated": False, "step": 1},
            },
            {
                "type": "implication",
                "ante": {"var": "b", "negated": False, "step": 1},
                "cons": {"var": "a", "negated": False, "step": 0},
            },
            {
                "type": "disjunction",
                "literals": [
                    {"var": "b", "negated": True, "step": 1},
                    {"var": "a", "negated": True, "step": 1},
                ],
            },
            {
                "type": "implication",
                "ante": {"var": "a", "negated": True, "step": 1},
                "cons": {"var": "b", "negated": True, "step": 0},
            },
            {
                "type": "implication",
                "ante": {"var": "b", "negated": True, "step": 0},
                "cons": {"var": "a", "negated": False, "step": 2},
            },
            {
                "type": "implication",
                "ante": {"var": "a", "negated": False, "step": 2},
                "cons": {"var": "b", "negated": False, "step": 2},
            },
        ],
    }


@pytest.fixture
def large_horizon_spec() -> dict:
    """Spec with n * (horizon + 1) = 4 * 5 = 20 > 16 (exceeds BF_CAP)."""
    return {
        "theory": "temporal_clause_logic",
        "propositions": ["a", "b", "c", "d"],
        "horizon": 4,
        "clauses": [
            {"type": "assertion", "lit": {"var": "a", "negated": False}},
            {
                "type": "implication",
                "ante": {"var": "a", "negated": False},
                "cons": {"var": "b", "negated": False},
            },
            {
                "type": "disjunction",
                "literals": [
                    {"var": "b", "negated": True},
                    {"var": "c", "negated": True},
                ],
            },
            {
                "type": "implication",
                "ante": {"var": "c", "negated": True},
                "cons": {"var": "d", "negated": False},
            },
        ],
    }
