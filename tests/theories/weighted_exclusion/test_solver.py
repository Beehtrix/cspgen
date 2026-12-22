import copy

import pytest

from theories.base import SpecContractError
from theories.weighted_exclusion.solver import WeightedExclusionTheory

_THEORY = WeightedExclusionTheory()

_FORMAL_RECORD_KEYS = ("cut_weight", "Cut_weight", "cover", "bipartition", "flow_dict", "sat_certificate", "unsat_certificate")


def test_k22_unit_sat(k22_unit_spec):
    result = _THEORY.solve(k22_unit_spec)
    assert result.sat is True
    assert result.formal_record["cut_weight"] == 2.0
    assert result.formal_record["Cut_weight"] == 2.0
    assert result.formal_record["sat_certificate"] == "SAT"
    assert result.formal_record["unsat_certificate"] is None
    flow_dict = result.formal_record["flow_dict"]
    assert isinstance(flow_dict, dict)
    v_left = set(result.formal_record["bipartition"][0])
    assert sum(sum(flow_dict.get(u, {}).values()) for u in v_left) == 2.0
    assert result.model is not None
    assert "cover" in result.model
    assert len(result.model["cover"]) > 0


def test_k22_unit_unsat(k22_unsat_spec):
    result = _THEORY.solve(k22_unsat_spec)
    assert result.sat is False
    assert result.formal_record["cut_weight"] == 2.0
    assert result.formal_record["Cut_weight"] is None
    assert result.formal_record["cover"] is None
    assert result.formal_record["sat_certificate"] is None
    cert = result.formal_record["unsat_certificate"]
    assert cert is not None
    assert cert["type"] == "min_cut"
    assert "flow_dict" in cert
    assert result.formal_record["flow_dict"] == cert["flow_dict"]


def test_k22_weighted_sat_cover_weight(k22_weighted_spec):
    # a:3,b:3,c:1,d:1 -> tau_w=2; min-cut picks the cheap right side
    result = _THEORY.solve(k22_weighted_spec)
    assert result.sat is True
    assert result.model is not None
    cover = result.model["cover"]
    total_weight = sum(k22_weighted_spec["weights"][v] for v in cover)
    assert total_weight <= k22_weighted_spec["budget"]


def test_path_sat():
    spec = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c"],
        "conflicts": [["a", "b"], ["b", "c"]],
        "weights": {"a": 1, "b": 1, "c": 1},
        "budget": 1.0,
    }
    result = _THEORY.solve(spec)
    assert result.sat is True
    assert result.formal_record["cut_weight"] == 1.0


def test_empty_conflicts_sat():
    spec = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b"],
        "conflicts": [],
        "weights": {"a": 1, "b": 1},
        "budget": 0.0,
    }
    result = _THEORY.solve(spec)
    assert result.sat is True
    assert result.formal_record["cut_weight"] == 0.0
    assert result.formal_record["flow_dict"] == {}
    assert result.model is not None
    assert result.model["cover"] == []


def test_non_bipartite_raises():
    spec = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c"],
        "conflicts": [["a", "b"], ["b", "c"], ["a", "c"]],
        "weights": {"a": 1, "b": 1, "c": 1},
        "budget": 1.0,
    }
    with pytest.raises(SpecContractError):
        _THEORY.solve(spec)


def test_formal_record_keys_present_sat(k22_unit_spec):
    result = _THEORY.solve(k22_unit_spec)
    for key in _FORMAL_RECORD_KEYS:
        assert key in result.formal_record, f"missing key {key!r}"


def test_formal_record_keys_present_unsat(k22_unsat_spec):
    result = _THEORY.solve(k22_unsat_spec)
    for key in _FORMAL_RECORD_KEYS:
        assert key in result.formal_record, f"missing key {key!r}"


def test_cut_weight_on_sat_matches_cut_weight(k22_unit_spec):
    result = _THEORY.solve(k22_unit_spec)
    assert result.formal_record["Cut_weight"] == result.formal_record["cut_weight"]


def test_cut_weight_none_on_unsat(k22_unsat_spec):
    result = _THEORY.solve(k22_unsat_spec)
    assert result.formal_record["Cut_weight"] is None


def test_make_twin_gives_unsat(k22_unit_spec):
    twin = _THEORY.make_twin(k22_unit_spec)
    result = _THEORY.solve(twin)
    assert result.sat is False
    assert twin["budget"] == 1.0  # tau_w=2 -> budget=1.0


def test_make_unconstrained_gives_sat(k22_unsat_spec):
    unconstrained = _THEORY.make_unconstrained(k22_unsat_spec)
    result = _THEORY.solve(unconstrained)
    assert result.sat is True


def test_make_twin_empty_conflicts_raises():
    spec = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b"],
        "conflicts": [],
        "weights": {"a": 1, "b": 1},
        "budget": 0.0,
    }
    with pytest.raises(ValueError):
        _THEORY.make_twin(spec)


def test_make_twin_and_make_unconstrained_do_not_mutate_input(k22_unit_spec):
    snapshot = copy.deepcopy(k22_unit_spec)
    twin = _THEORY.make_twin(k22_unit_spec)
    assert k22_unit_spec == snapshot
    assert twin is not k22_unit_spec

    unconstrained = _THEORY.make_unconstrained(k22_unit_spec)
    assert k22_unit_spec == snapshot
    assert unconstrained is not k22_unit_spec


def test_make_twin_and_make_unconstrained_validate_malformed_specs():
    missing_key = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b"],
        "conflicts": [["a", "b"]],
        "weights": {"a": 1.0, "b": 1.0},
    }
    with pytest.raises(KeyError):
        _THEORY.make_twin(missing_key)
    with pytest.raises(KeyError):
        _THEORY.make_unconstrained(missing_key)

    odd_cycle = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c"],
        "conflicts": [["a", "b"], ["b", "c"], ["c", "a"]],
        "weights": {"a": 1.0, "b": 1.0, "c": 1.0},
        "budget": 2.0,
    }
    with pytest.raises(SpecContractError):
        _THEORY.make_twin(odd_cycle)

    bad_weight = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b"],
        "conflicts": [["a", "b"]],
        "weights": {"a": -1.0, "b": 1.0},
        "budget": 1.0,
    }
    with pytest.raises(ValueError):
        _THEORY.make_twin(bad_weight)
    with pytest.raises(ValueError):
        _THEORY.make_unconstrained(bad_weight)


def test_solve_accepts_canonical_semantics_and_rejects_invalid(k22_unit_spec):
    valid = {
        **k22_unit_spec,
        "semantics": {
            "budget_inclusive": True,
            "conflicts_undirected": True,
            "cover_requirement": "at_least_one_endpoint_per_conflict",
        },
    }
    res = _THEORY.solve(valid)
    assert res.sat is True

    for bad_sem in (
        None,
        {"unknown_rule": True},
        {"budget_inclusive": False},
        {"budget_inclusive": 1},
        {"conflicts_undirected": False},
        {"cover_requirement": "both_endpoints"},
    ):
        with pytest.raises(ValueError, match="semantics"):
            _THEORY.solve({**k22_unit_spec, "semantics": bad_sem})
