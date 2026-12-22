import pytest

from theories.base import TheoryBoundaryError
from theories.pair_exclusion.solver import PairExclusionTheory

_THEORY = PairExclusionTheory()

_BASE_SPEC = {
    "objects": ["E", "A", "B"],
    "escort": "E",
    "capacity": 1,
    "start": {"E": "L", "A": "L", "B": "L"},
    "goal":  {"E": "R", "A": "R", "B": "R"},
    "predation": [["A", "B"]],
}


def test_valid_boundary_passes():
    _THEORY.validate_boundary_conditions(_BASE_SPEC)


def test_invalid_start_raises():
    spec = {**_BASE_SPEC, "start": {"E": "L", "A": "R", "B": "R"}}
    with pytest.raises(TheoryBoundaryError, match="start"):
        _THEORY.validate_boundary_conditions(spec)


def test_invalid_goal_raises():
    spec = {**_BASE_SPEC, "goal": {"E": "R", "A": "L", "B": "L"}}
    with pytest.raises(TheoryBoundaryError, match="goal"):
        _THEORY.validate_boundary_conditions(spec)
