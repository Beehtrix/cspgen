import copy
import math
from collections.abc import Callable
from typing import Any

import pytest

from theories.weighted_exclusion.replay_validator import validate_witness
from theories.weighted_exclusion.solver import WeightedExclusionTheory

_THEORY = WeightedExclusionTheory()

_K22_UNIT_SPEC = {
    "theory": "weighted_exclusion",
    "entities": ["a", "b", "c", "d"],
    "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
    "weights": {"a": 1, "b": 1, "c": 1, "d": 1},
    "budget": 2.0,
}

_K22_WEIGHTED_SPEC = {
    "theory": "weighted_exclusion",
    "entities": ["a", "b", "c", "d"],
    "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
    "weights": {"a": 3, "b": 3, "c": 1, "d": 1},
    "budget": 2.0,
}


@pytest.fixture(scope="module")
def pristine_model() -> dict[str, Any]:
    result = _THEORY.solve(_K22_UNIT_SPEC)
    assert result.model is not None
    return result.model


def test_pristine_model_valid(pristine_model: dict[str, Any]) -> None:
    assert validate_witness(_K22_UNIT_SPEC, pristine_model) is True


@pytest.mark.parametrize(
    ("tamper_fn", "label"),
    [
        (lambda m: m.__setitem__("cover", m["cover"][:1]) or m, "dropped_entity_exposes_conflict"),
        (lambda m: m.__setitem__("cover", [*m["cover"], "ghost"]) or m, "ghost_entity"),
        (
            lambda m: m.__setitem__("cover", [m["cover"][0], m["cover"][0]]) or m,
            "duplicate_entity",
        ),
        (
            lambda m: m.__setitem__("cover", ["a", "b", "c", "d"]) or m,
            "exceeds_budget",
        ),
        (lambda m: m.__setitem__("cover", []) or m, "empty_cover_with_conflicts"),
    ],
)
def test_replay_validator_tampered(
    pristine_model: dict[str, Any],
    tamper_fn: Callable[[dict[str, Any]], Any],
    label: str,
) -> None:
    model = copy.deepcopy(pristine_model)
    tamper_fn(model)
    assert not validate_witness(_K22_UNIT_SPEC, model), f"{label} should be rejected"


def test_valid_cover_left_side():
    model = {"cover": ["a", "b"]}
    assert validate_witness(_K22_UNIT_SPEC, model) is True


def test_valid_cover_right_side_weighted():
    # c and d have weight 1 each; total 2.0 <= budget 2.0
    model = {"cover": ["c", "d"]}
    assert validate_witness(_K22_WEIGHTED_SPEC, model) is True


def test_remove_entity_exposes_conflict():
    # cover=[a] only: conflict b-c uncovered (b not in cover, c not in cover)
    model = {"cover": ["a"]}
    assert validate_witness(_K22_UNIT_SPEC, model) is False


def test_ghost_entity_in_cover():
    # "x" is not in spec['entities']
    model = {"cover": ["a", "b", "x"]}
    assert validate_witness(_K22_UNIT_SPEC, model) is False


def test_cover_weight_exceeds_budget():
    # cover = {a, b, c, d}: total weight 4.0 > budget 2.0
    model = {"cover": ["a", "b", "c", "d"]}
    assert validate_witness(_K22_UNIT_SPEC, model) is False


def test_empty_model_with_conflicts():
    model = {}
    assert validate_witness(_K22_UNIT_SPEC, model) is False


def test_cover_does_not_cover_all_conflicts():
    # cover = [c] only: conflict a-d uncovered (a not in cover, d not in cover)
    model = {"cover": ["c"]}
    assert validate_witness(_K22_UNIT_SPEC, model) is False


def test_duplicate_entities_in_cover_rejected():
    # Path a-b-c with w(b)=1, budget=2.0: ["b", "b"] has weight sum 2.0 <= 2.0
    # and covers both edges, so only duplicate detection rejects it.
    spec = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c"],
        "conflicts": [["a", "b"], ["b", "c"]],
        "weights": {"a": 1, "b": 1, "c": 1},
        "budget": 2.0,
    }
    assert validate_witness(spec, {"cover": ["b", "b"]}) is False
    assert validate_witness(spec, {"cover": ["b"]}) is True


@pytest.mark.parametrize(
    "bad_model",
    [
        None,
        ["a", "b"],
        "cover",
        {"cover": None},
        {"cover": "ab"},
        {"cover": [{}]},
        {"cover": [["a"]]},
    ],
)
def test_malformed_model_and_cover_types_rejected(bad_model: Any) -> None:
    assert validate_witness(_K22_UNIT_SPEC, bad_model) is False


def test_replay_validator_accepts_canonical_semantics_and_rejects_invalid(
    pristine_model: dict[str, Any],
) -> None:
    canonical = {
        **_K22_UNIT_SPEC,
        "semantics": {
            "budget_inclusive": True,
            "conflicts_undirected": True,
            "cover_requirement": "at_least_one_endpoint_per_conflict",
        },
    }
    assert validate_witness(canonical, pristine_model) is True

    with pytest.raises(ValueError, match="semantics"):
        validate_witness(
            {**_K22_UNIT_SPEC, "semantics": {"budget_inclusive": False}},
            pristine_model,
        )


def test_replay_validator_rejects_nan_and_bool_budget_and_weights(
    pristine_model: dict[str, Any],
) -> None:
    assert validate_witness({**_K22_UNIT_SPEC, "budget": math.nan}, pristine_model) is False
    assert validate_witness({**_K22_UNIT_SPEC, "budget": True}, pristine_model) is False
    bad_weights = {**_K22_UNIT_SPEC["weights"], pristine_model["cover"][0]: math.nan}
    assert validate_witness({**_K22_UNIT_SPEC, "weights": bad_weights}, pristine_model) is False
