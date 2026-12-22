import pytest


@pytest.fixture
def k22_unit_spec():
    return {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c", "d"],
        "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "weights": {"a": 1, "b": 1, "c": 1, "d": 1},
        "budget": 2.0,
    }


@pytest.fixture
def k22_unsat_spec(k22_unit_spec):
    twin = dict(k22_unit_spec)
    twin["budget"] = 1.0
    return twin


@pytest.fixture
def k22_weighted_spec():
    # a:3,b:3 on left; c:1,d:1 on right -> tau_w=2 (cover {c,d}); SAT at budget=2.0
    return {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c", "d"],
        "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "weights": {"a": 3, "b": 3, "c": 1, "d": 1},
        "budget": 2.0,
    }


def path_spec(budget: float) -> dict:
    # 3-entity path: a-b-c; b covers both; tau_w = w(b) = 1
    return {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c"],
        "conflicts": [["a", "b"], ["b", "c"]],
        "weights": {"a": 1, "b": 1, "c": 1},
        "budget": budget,
    }
