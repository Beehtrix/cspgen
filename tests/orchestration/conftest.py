import pytest


@pytest.fixture
def wgc_unsat_spec():
    return {
        "theory": "pair_exclusion",
        "objects": ["F", "W", "G", "C"],
        "escort": "F",
        "start": {"F": "L", "W": "L", "G": "L", "C": "L"},
        "goal": {"F": "R", "W": "R", "G": "R", "C": "R"},
        "predation": [["W", "G"], ["G", "C"]],
        "capacity": 0,
    }
