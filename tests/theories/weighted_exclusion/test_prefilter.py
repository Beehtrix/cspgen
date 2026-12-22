import math
from typing import Any

import pytest

from theories.weighted_exclusion.prefilter import prefilter

_K22_SPEC = {
    "theory": "weighted_exclusion",
    "entities": ["a", "b", "c", "d"],
    "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
    "weights": {"a": 1, "b": 1, "c": 1, "d": 1},
    "budget": 2.0,
}


def test_bipartite_no_target_accepts():
    assert prefilter(_K22_SPEC) is True


def test_bipartite_correct_target_accepts():
    spec = dict(_K22_SPEC)
    spec["target_cut_weight"] = 2.0
    assert prefilter(spec) is True


def test_bipartite_wrong_target_rejects():
    spec = dict(_K22_SPEC)
    spec["target_cut_weight"] = 99.0
    assert prefilter(spec) is False


def test_non_bipartite_rejects():
    spec = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c"],
        "conflicts": [["a", "b"], ["b", "c"], ["a", "c"]],
        "weights": {"a": 1, "b": 1, "c": 1},
        "budget": 1.0,
    }
    assert prefilter(spec) is False


def test_missing_entities_raises():
    spec = {
        "theory": "weighted_exclusion",
        "conflicts": [["a", "b"]],
        "weights": {"a": 1, "b": 1},
        "budget": 1.0,
    }
    with pytest.raises(KeyError):
        prefilter(spec)


def test_missing_conflicts_raises():
    spec = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b"],
        "weights": {"a": 1, "b": 1},
        "budget": 1.0,
    }
    with pytest.raises(KeyError):
        prefilter(spec)


@pytest.mark.parametrize(
    "bad_spec",
    [
        None,
        "not_a_dict",
        {**_K22_SPEC, "entities": [["a"], "b", "c", "d"]},
        {**_K22_SPEC, "entities": ["a", "a", "c", "d"]},
        {**_K22_SPEC, "entities": ["a"]},
        {**_K22_SPEC, "conflicts": [[{}, "c"]]},
        {**_K22_SPEC, "conflicts": [["a", "a"]]},
        {**_K22_SPEC, "conflicts": [["a", "c"], ["a", "c"]]},
        {**_K22_SPEC, "conflicts": [["a", "c"], ["c", "a"]]},
        {**_K22_SPEC, "conflicts": [["a", "ghost"]]},
        {**_K22_SPEC, "conflicts": [["a"]]},
        {**_K22_SPEC, "weights": {"a": True, "b": 1, "c": 1, "d": 1}},
        {**_K22_SPEC, "weights": {"a": False, "b": 1, "c": 1, "d": 1}},
        {**_K22_SPEC, "weights": {"a": 0.0, "b": 1, "c": 1, "d": 1}},
        {**_K22_SPEC, "weights": {"a": -1.0, "b": 1, "c": 1, "d": 1}},
        {**_K22_SPEC, "weights": {"a": math.nan, "b": 1, "c": 1, "d": 1}},
        {**_K22_SPEC, "weights": {"a": math.inf, "b": 1, "c": 1, "d": 1}},
        {**_K22_SPEC, "weights": {"a": -math.inf, "b": 1, "c": 1, "d": 1}},
        {**_K22_SPEC, "budget": True},
        {**_K22_SPEC, "budget": False},
        {**_K22_SPEC, "budget": -1.0},
        {**_K22_SPEC, "budget": math.nan},
        {**_K22_SPEC, "budget": math.inf},
        {**_K22_SPEC, "budget": -math.inf},
        {**_K22_SPEC, "target_cut_weight": True},
        {**_K22_SPEC, "target_cut_weight": False},
        {**_K22_SPEC, "target_cut_weight": math.nan},
        {**_K22_SPEC, "target_cut_weight": math.inf},
        {**_K22_SPEC, "target_cut_weight": -math.inf},
    ],
)
def test_prefilter_rejects_malformed_inputs_without_raising(bad_spec: Any):
    assert prefilter(bad_spec) is False
