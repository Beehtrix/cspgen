"""Shared pytest fixtures for parallel_workflow_cover theory tests.

Regression spec: fan-in A->C, B->C with workers=2.
  alpha(G) = 2 (antichain {A, B}), minimum chain cover = [[A, C], [B]] or [[A], [B, C]].

UNSAT twin: same graph, workers=1. alpha=2 > 1 -> UNSAT-budget.
"""

import pytest


@pytest.fixture
def regression_spec():
    return {
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "C"], ["B", "C"]],
        "workers": 2,
    }


@pytest.fixture
def unsat_twin():
    return {
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "C"], ["B", "C"]],
        "workers": 1,
    }
