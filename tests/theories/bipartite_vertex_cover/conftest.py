"""
Shared pytest fixtures for bipartite_vertex_cover theory tests.

Provides k22_spec (K_{2,2} complete bipartite graph, tau=2) and
k22_unsat_spec (same graph, k=1 < tau=2).
"""

import pytest


@pytest.fixture
def k22_spec():
    # K_{2,2} complete bipartite graph: tau=2
    return {
        "theory": "bipartite_vertex_cover",
        "vertices": ["a", "b", "c", "d"],
        "edges": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "k": 2,
    }


@pytest.fixture
def k22_unsat_spec(k22_spec):
    twin = dict(k22_spec)
    twin["k"] = 1
    return twin


def path_spec(k: int) -> dict:
    # 3-vertex path: a-b-c (bipartite: {a,c} vs {b}), tau=1
    return {
        "theory": "bipartite_vertex_cover",
        "vertices": ["a", "b", "c"],
        "edges": [["a", "b"], ["b", "c"]],
        "k": k,
    }
