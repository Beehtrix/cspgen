from typing import Any

import pytest

from theories.weighted_exclusion.valid_state import valid_state, validate_semantics

_K22_SPEC = {
    "theory": "weighted_exclusion",
    "entities": ["a", "b", "c", "d"],
    "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
    "weights": {"a": 1, "b": 1, "c": 1, "d": 1},
    "budget": 2.0,
}


def test_left_side_cover_valid():
    # a and b cover all conflicts: a-c, a-d, b-c, b-d
    state = {"a": True, "b": True, "c": False, "d": False}
    assert valid_state(_K22_SPEC, state) is True


def test_right_side_cover_valid():
    # c and d cover all conflicts
    state = {"a": False, "b": False, "c": True, "d": True}
    assert valid_state(_K22_SPEC, state) is True


def test_single_entity_incomplete_cover():
    # only a: conflict b-c uncovered (b not in cover, c not in cover)
    state = {"a": True, "b": False, "c": False, "d": False}
    assert valid_state(_K22_SPEC, state) is False


def test_empty_cover_with_conflicts():
    state = {"a": False, "b": False, "c": False, "d": False}
    assert valid_state(_K22_SPEC, state) is False


def test_empty_conflicts_accepts_empty_cover():
    spec = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b"],
        "conflicts": [],
        "weights": {"a": 1, "b": 1},
        "budget": 0.0,
    }
    state = {"a": False, "b": False}
    assert valid_state(spec, state) is True


def test_validate_semantics_accepts_absent_and_canonical():
    validate_semantics(_K22_SPEC)
    validate_semantics({
        **_K22_SPEC,
        "semantics": {
            "budget_inclusive": True,
            "conflicts_undirected": True,
            "cover_requirement": "at_least_one_endpoint_per_conflict",
        },
    })
    validate_semantics({**_K22_SPEC, "semantics": {"budget_inclusive": True}})


@pytest.mark.parametrize(
    "bad_semantics",
    [
        None,
        "canonical",
        ["budget_inclusive"],
        123,
        {"unknown_rule": True},
        {1: True},
        {"budget_inclusive": False},
        {"budget_inclusive": 1},
        {"budget_inclusive": "true"},
        {"conflicts_undirected": False},
        {"conflicts_undirected": 1},
        {"cover_requirement": "both_endpoints"},
        {"cover_requirement": 1},
        {"cover_requirement": True},
        {"cover_requirement": None},
    ],
)
def test_validate_semantics_rejects_invalid_values(bad_semantics: Any):
    with pytest.raises(ValueError, match="semantics"):
        validate_semantics({**_K22_SPEC, "semantics": bad_semantics})
