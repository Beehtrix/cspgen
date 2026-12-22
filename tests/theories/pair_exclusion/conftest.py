"""
shared pytest fixtures for pair_exclusion theory tests.

Provides wgc_spec (Wolf-Goat-Cabbage, the canonical n=4 tau=2 instance) and
path_predation_spec (path graph P_4, used to exercise capacity sensitivity).
"""

import pytest


@pytest.fixture
def wgc_spec():
    return {
        "theory": "pair_exclusion",
        "objects": ["F", "W", "G", "C"],
        "escort": "F",
        "start": {"F": "L", "W": "L", "G": "L", "C": "L"},
        "goal":  {"F": "R", "W": "R", "G": "R", "C": "R"},
        "predation": [["W", "G"], ["G", "C"]],
        "capacity": 1,
    }


def path_predation_spec(capacity):
    return {
        "theory": "pair_exclusion",
        "objects": ["F", "X", "K", "T", "V"],
        "escort": "F",
        "start": {o: "L" for o in ["F", "X", "K", "T", "V"]},
        "goal":  {o: "R" for o in ["F", "X", "K", "T", "V"]},
        "predation": [["X", "K"], ["K", "T"], ["T", "V"]],
        "capacity": capacity,
    }
