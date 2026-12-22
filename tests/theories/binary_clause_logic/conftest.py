"""
Shared pytest fixtures for binary_clause_logic theory tests.

Provides the regression pin spec (3-proposition alarm scenario) and its
UNSAT twin as inline fixtures. No JSON file loading - the spec file does
not exist until after the generator runs.
"""

import copy

import pytest


@pytest.fixture
def regression_spec():
    return {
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


@pytest.fixture
def unsat_twin(regression_spec):
    twin = copy.deepcopy(regression_spec)
    twin["clauses"].append(
        {"type": "assertion", "lit": {"var": "alarm_silent", "negated": True}}
    )
    return twin
