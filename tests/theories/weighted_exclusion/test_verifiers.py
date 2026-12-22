"""Unit tests for certifying_verifier and verifier in theories/weighted_exclusion."""

from __future__ import annotations

import copy
import logging
import math

import pytest

from theories.weighted_exclusion import verifier as weighted_exclusion_verifier
from theories.weighted_exclusion.certifying_verifier import verify_candidate
from theories.weighted_exclusion.solver import WeightedExclusionTheory
from theories.weighted_exclusion.verifier import verify

_THEORY = WeightedExclusionTheory()


def _make_certified_sat_spec() -> dict:
    base = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c", "d"],
        "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "weights": {"a": 1, "b": 1, "c": 2, "d": 2},
        "budget": 2.0,
    }
    res = _THEORY.solve(base)
    assert res.sat is True
    return {
        **base,
        "sat": True,
        "cut_weight": res.formal_record["cut_weight"],
        "cover": res.formal_record["cover"],
        "bipartition": res.formal_record["bipartition"],
        "flow_dict": res.formal_record["flow_dict"],
    }


def _make_certified_unsat_spec(
    weights: dict | None = None,
    budget: float = 1.5,
) -> dict:
    base = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c", "d"],
        "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "weights": weights or {"a": 1, "b": 1, "c": 1, "d": 1},
        "budget": budget,
    }
    res = _THEORY.solve(base)
    assert res.sat is False
    unsat_cert = res.formal_record["unsat_certificate"]
    assert unsat_cert is not None
    return {
        **base,
        "sat": False,
        "cut_weight": res.formal_record["cut_weight"],
        "bipartition": res.formal_record["bipartition"],
        "cut_partition": unsat_cert["cut_partition"],
        "flow_dict": unsat_cert["flow_dict"],
    }


# ---------------------------------------------------------------------------
# certifying_verifier.verify_candidate
# ---------------------------------------------------------------------------


def test_certifying_verifier_valid_sat():
    spec = _make_certified_sat_spec()
    ok, reason = verify_candidate(spec)
    assert ok is True, reason
    assert reason == ""


def test_certifying_verifier_valid_sat_empty_conflicts():
    spec = {
        "entities": ["a", "b"],
        "conflicts": [],
        "weights": {"a": 1.0, "b": 1.0},
        "budget": 0.0,
        "sat": True,
        "bipartition": [["a", "b"], []],
        "cut_weight": 0.0,
        "cover": [],
        "flow_dict": {},
    }
    ok, reason = verify_candidate(spec)
    assert ok is True, reason


def test_certifying_verifier_valid_unsat():
    spec = _make_certified_unsat_spec()
    ok, reason = verify_candidate(spec)
    assert ok is True, reason


def test_certifying_verifier_unsat_empty_s_partition():
    # C* = V_L = {a, b} => S = [], T = {a, b, c, d}
    spec = {
        "entities": ["a", "b", "c", "d"],
        "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "weights": {"a": 1.0, "b": 1.0, "c": 5.0, "d": 5.0},
        "budget": 1.5,
        "sat": False,
        "bipartition": [["a", "b"], ["c", "d"]],
        "cut_weight": 2.0,
        "cut_partition": [[], ["a", "b", "c", "d"]],
        "flow_dict": {"a": {"c": 1.0}, "b": {"d": 1.0}},
    }
    ok, reason = verify_candidate(spec)
    assert ok is True, reason


def test_certifying_verifier_unsat_empty_t_partition():
    # C* = V_R = {c, d} => S = {a, b, c, d}, T = []
    spec = {
        "entities": ["a", "b", "c", "d"],
        "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "weights": {"a": 5.0, "b": 5.0, "c": 1.0, "d": 1.0},
        "budget": 1.5,
        "sat": False,
        "bipartition": [["a", "b"], ["c", "d"]],
        "cut_weight": 2.0,
        "cut_partition": [["a", "b", "c", "d"], []],
        "flow_dict": {"a": {"c": 1.0}, "b": {"d": 1.0}},
    }
    ok, reason = verify_candidate(spec)
    assert ok is True, reason


def test_certifying_verifier_rejects_duplicate_cover():
    spec = {
        "entities": ["a", "b", "c"],
        "conflicts": [["a", "b"], ["b", "c"]],
        "weights": {"a": 1.0, "b": 1.0, "c": 1.0},
        "budget": 2.0,
        "sat": True,
        "bipartition": [["a", "c"], ["b"]],
        "cut_weight": 2.0,
        "cover": ["b", "b"],
        "flow_dict": {"a": {"b": 1.0}, "b": {}},
    }
    ok, reason = verify_candidate(spec)
    assert ok is False
    assert "duplicate" in reason


def test_certifying_verifier_sat_option_b_rejections():
    sat_spec = _make_certified_sat_spec()

    # Missing flow_dict on SAT
    no_flow = copy.deepcopy(sat_spec)
    del no_flow["flow_dict"]
    ok, reason = verify_candidate(no_flow)
    assert ok is False
    assert "flow_dict" in reason

    # Capacity violation on SAT flow_dict
    over_cap = copy.deepcopy(sat_spec)
    u0, u1 = over_cap["bipartition"][0]
    v0, v1 = over_cap["bipartition"][1]
    over_cap["weights"][u0] = 1.0
    over_cap["weights"][u1] = 1.0
    over_cap["flow_dict"] = {u0: {v0: 1.5}, u1: {v1: 0.5}, v0: {}, v1: {}}
    ok, reason = verify_candidate(over_cap)
    assert ok is False
    assert "exceeds capacity" in reason

    # Non-conflict flow edge on SAT (path a-b-c-d has no a-d conflict)
    p4_bad_edge = {
        "entities": ["a", "b", "c", "d"],
        "conflicts": [["a", "b"], ["b", "c"], ["c", "d"]],
        "weights": {"a": 1.0, "b": 1.0, "c": 1.0, "d": 1.0},
        "budget": 2.0,
        "sat": True,
        "bipartition": [["a", "c"], ["b", "d"]],
        "cut_weight": 2.0,
        "cover": ["b", "c"],
        "flow_dict": {"a": {"d": 1.0}, "c": {"b": 1.0}, "b": {}, "d": {}},
    }
    ok, reason = verify_candidate(p4_bad_edge)
    assert ok is False
    assert "not a declared conflict" in reason

    # P4 suboptimal SAT cover forgery (cover=["a","c"] weight 4 beats min side weight 4,
    # no isolated nodes, true tau_w=2 via ["b","c"]): rejected by strong duality
    p4_suboptimal = {
        "entities": ["a", "b", "c", "d"],
        "conflicts": [["a", "b"], ["b", "c"], ["c", "d"]],
        "weights": {"a": 3.0, "b": 1.0, "c": 1.0, "d": 3.0},
        "budget": 4.0,
        "sat": True,
        "bipartition": [["a", "c"], ["b", "d"]],
        "cut_weight": 4.0,
        "cover": ["a", "c"],
        "flow_dict": {"a": {"b": 1.0}, "c": {"d": 1.0}, "b": {}, "d": {}},
    }
    ok, reason = verify_candidate(p4_suboptimal)
    assert ok is False
    assert "|f*|" in reason


@pytest.mark.parametrize(
    "bad_cut_partition",
    [
        [["a", "a", "b"], ["c", "d"]],  # duplicate in S
        [["a", "b"], ["c", "c", "d"]],  # duplicate in T
        [["a", "b", "c"], ["c", "d"]],  # overlap on c
        [["a", "b"], ["c"]],  # missing d
        [["a", "b"], ["c", "d", "ghost"]],  # unknown entity
    ],
)
def test_certifying_verifier_rejects_invalid_cut_partition(bad_cut_partition):
    spec = _make_certified_unsat_spec()
    spec["cut_partition"] = bad_cut_partition
    ok, _ = verify_candidate(spec)
    assert ok is False


@pytest.mark.parametrize("bad_val", [math.nan, math.inf, -math.inf])
def test_certifying_verifier_rejects_nonfinite_numbers(bad_val):
    sat_spec = _make_certified_sat_spec()

    s_budget = copy.deepcopy(sat_spec)
    s_budget["budget"] = bad_val
    assert verify_candidate(s_budget)[0] is False

    s_weight = copy.deepcopy(sat_spec)
    s_weight["weights"][sat_spec["cover"][0]] = bad_val
    assert verify_candidate(s_weight)[0] is False

    s_cw = copy.deepcopy(sat_spec)
    s_cw["cut_weight"] = bad_val
    assert verify_candidate(s_cw)[0] is False

    unsat_spec = _make_certified_unsat_spec()

    u_cw = copy.deepcopy(unsat_spec)
    u_cw["cut_weight"] = bad_val
    assert verify_candidate(u_cw)[0] is False

    u_weight = copy.deepcopy(unsat_spec)
    u_weight["weights"]["a"] = bad_val
    assert verify_candidate(u_weight)[0] is False

    u_flow = copy.deepcopy(unsat_spec)
    first_src = next(iter(u_flow["flow_dict"]))
    first_dst = next(iter(u_flow["flow_dict"][first_src]))
    u_flow["flow_dict"][first_src][first_dst] = bad_val
    assert verify_candidate(u_flow)[0] is False


# ---------------------------------------------------------------------------
# verifier.verify
# ---------------------------------------------------------------------------


def test_verifier_valid_sat_and_unsat():
    sat_base = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c", "d"],
        "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "weights": {"a": 1, "b": 1, "c": 2, "d": 2},
        "budget": 2.0,
    }
    sat_res = _THEORY.solve(sat_base)
    sat_spec = {**sat_base, **sat_res.formal_record}
    assert verify(sat_spec, name="sat_test", require_cert=True) is True

    unsat_base = {**sat_base, "budget": 1.0}
    unsat_res = _THEORY.solve(unsat_base)
    unsat_spec = {**unsat_base, **unsat_res.formal_record}
    assert verify(unsat_spec, name="unsat_test", require_cert=True) is True


def test_verifier_rejects_duplicate_cover_sat():
    # Path a-b-c: tau_w = 1 (cover ["b"]). With cover=["b", "b"], sum=2 != tau_w=1,
    # and even if cut_weight matched, duplicate check must fail.
    spec = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c"],
        "conflicts": [["a", "b"], ["b", "c"]],
        "weights": {"a": 1, "b": 1, "c": 1},
        "budget": 2.0,
        "cover": ["b", "b"],
    }
    assert verify(spec, name="dup_cover", require_cert=True) is False


def test_verifier_rejects_corrupted_sat_flow_dict():
    sat_base = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c", "d"],
        "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "weights": {"a": 1, "b": 1, "c": 2, "d": 2},
        "budget": 2.0,
    }
    sat_res = _THEORY.solve(sat_base)
    sat_spec = {**sat_base, **sat_res.formal_record}
    u0, u1 = sat_spec["bipartition"][0]
    v0, v1 = sat_spec["bipartition"][1]
    sat_spec["flow_dict"] = {u0: {v0: 1.0}, u1: {v1: 0.5}, v0: {}, v1: {}}
    assert verify(sat_spec, name="bad_sat_flow", require_cert=True) is False


@pytest.mark.parametrize("bad_val", [math.nan, math.inf, -math.inf])
def test_verifier_rejects_nonfinite_budget_and_weights(bad_val):
    base: dict = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b"],
        "conflicts": [["a", "b"]],
        "weights": {"a": 1.0, "b": 1.0},
        "budget": 1.0,
    }

    bad_budget = copy.deepcopy(base)
    bad_budget["budget"] = bad_val
    with pytest.raises(ValueError, match="finite"):
        verify(bad_budget)

    bad_weight = copy.deepcopy(base)
    bad_weight["weights"]["a"] = bad_val
    with pytest.raises(ValueError, match="finite"):
        verify(bad_weight)


def test_certifying_verifier_rejects_domain_and_partition_violations():
    sat_spec = _make_certified_sat_spec()

    # Zero and negative weights
    zero_w = copy.deepcopy(sat_spec)
    zero_w["weights"]["a"] = 0.0
    assert verify_candidate(zero_w)[0] is False

    neg_w = copy.deepcopy(sat_spec)
    neg_w["weights"]["a"] = -1.0
    assert verify_candidate(neg_w)[0] is False

    # Extra and missing weight keys
    extra_w = copy.deepcopy(sat_spec)
    extra_w["weights"]["ghost"] = 1.0
    assert verify_candidate(extra_w)[0] is False

    missing_w = copy.deepcopy(sat_spec)
    del missing_w["weights"]["a"]
    assert verify_candidate(missing_w)[0] is False

    # Negative budget
    neg_b = copy.deepcopy(sat_spec)
    neg_b["budget"] = -0.1
    assert verify_candidate(neg_b)[0] is False

    # len(entities) < 2
    one_ent = copy.deepcopy(sat_spec)
    one_ent["entities"] = ["a"]
    one_ent["weights"] = {"a": 1.0}
    assert verify_candidate(one_ent)[0] is False

    # Duplicate entities
    dup_ent = copy.deepcopy(sat_spec)
    dup_ent["entities"] = ["a", "a", "c", "d"]
    assert verify_candidate(dup_ent)[0] is False

    # Duplicate elements in bipartition sides
    dup_bp = copy.deepcopy(sat_spec)
    dup_bp["bipartition"] = [["a", "a", "b"], ["c", "d"]]
    assert verify_candidate(dup_bp)[0] is False

    # Non-list bipartition sides
    nonlist_bp = copy.deepcopy(sat_spec)
    nonlist_bp["bipartition"] = ["ab", "cd"]
    assert verify_candidate(nonlist_bp)[0] is False

    # Mirror duplicate conflicts
    mirror_conf = copy.deepcopy(sat_spec)
    mirror_conf["conflicts"].append(["c", "a"])
    assert verify_candidate(mirror_conf)[0] is False


def test_verifier_n_gt_15_logs_warning_and_succeeds_with_networkx(
    caplog: pytest.LogCaptureFixture,
):
    entities = [f"e{i}" for i in range(16)]
    conflicts = [["e0", f"e{i}"] for i in range(1, 16)]
    weights = {e: 1.0 for e in entities}
    spec = {
        "theory": "weighted_exclusion",
        "entities": entities,
        "conflicts": conflicts,
        "weights": weights,
        "budget": 1.0,
    }
    with caplog.at_level(logging.WARNING, logger="theories.weighted_exclusion.verifier"):
        ok = verify(spec, name="n16_star", require_cert=False)
    assert ok is True
    assert any("BF_CAP" in rec.message for rec in caplog.records)


def test_verifier_total_engine_exhaustion_raises_runtime_error(
    monkeypatch: pytest.MonkeyPatch,
):
    spec = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b"],
        "conflicts": [["a", "b"]],
        "weights": {"a": 1.0, "b": 1.0},
        "budget": 1.0,
    }
    monkeypatch.setattr(weighted_exclusion_verifier, "_nx_solve", lambda s: (None, None))
    monkeypatch.setattr(weighted_exclusion_verifier, "_bf_solve", lambda s: (None, None, False))
    with pytest.raises(RuntimeError, match="inconclusive"):
        verify(spec, name="exhausted", require_cert=False)


def test_verifier_solver_sat_disagreement_returns_false(
    monkeypatch: pytest.MonkeyPatch,
):
    spec = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b"],
        "conflicts": [["a", "b"]],
        "weights": {"a": 1.0, "b": 1.0},
        "budget": 1.0,
    }
    monkeypatch.setattr(weighted_exclusion_verifier, "_nx_solve", lambda s: (True, 1.0))
    monkeypatch.setattr(weighted_exclusion_verifier, "_bf_solve", lambda s: (False, 1.0, True))
    assert verify(spec, name="sat_disagree", require_cert=False) is False


@pytest.mark.parametrize(
    ("nx_res", "bf_res"),
    [
        ((True, 2.0), (True, 3.0, True)),
        ((False, 2.0), (False, 3.0, True)),
        ((True, 2.0), (True, None, True)),
        ((False, 2.0), (False, None, True)),
        ((False, None), (False, 2.0, True)),
    ],
)
def test_verifier_solver_cut_weight_disagreement_returns_false(
    monkeypatch: pytest.MonkeyPatch,
    nx_res: tuple[bool, float | None],
    bf_res: tuple[bool, float | None, bool],
):
    spec = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b"],
        "conflicts": [["a", "b"]],
        "weights": {"a": 1.0, "b": 1.0},
        "budget": 1.0,
    }
    monkeypatch.setattr(weighted_exclusion_verifier, "_nx_solve", lambda s: nx_res)
    monkeypatch.setattr(weighted_exclusion_verifier, "_bf_solve", lambda s: bf_res)
    assert verify(spec, name="cw_disagree", require_cert=False) is False


def test_verifier_rejects_forged_unsat_certificates():
    unsat_base = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c", "d"],
        "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "weights": {"a": 1.0, "b": 1.0, "c": 2.0, "d": 2.0},
        "budget": 1.0,
    }
    unsat_res = _THEORY.solve(unsat_base)
    valid_unsat = {**unsat_base, **unsat_res.formal_record}
    assert verify(valid_unsat, name="valid_unsat", require_cert=True) is True

    # Missing cut_partition
    no_cp = copy.deepcopy(valid_unsat)
    del no_cp["unsat_certificate"]["cut_partition"]
    no_cp.pop("cut_partition", None)
    assert verify(no_cp, name="no_cp", require_cert=True) is False

    # Invalid cut_partition (reconstructed cover leaves conflict uncovered)
    bad_cp = copy.deepcopy(valid_unsat)
    bad_cp["unsat_certificate"]["cut_partition"] = [["a", "b"], ["c", "d"]]
    assert verify(bad_cp, name="bad_cp", require_cert=True) is False

    # flow_dict exceeding vertex capacity w(u)
    over_cap = copy.deepcopy(valid_unsat)
    u0, u1 = over_cap["bipartition"][0]
    v0, v1 = over_cap["bipartition"][1]
    over_cap["unsat_certificate"]["flow_dict"] = {
        u0: {v0: 1.5},
        u1: {v1: 0.5},
        v0: {},
        v1: {},
    }
    assert verify(over_cap, name="over_cap", require_cert=True) is False

    # flow_dict on non-conflict edge (remove [a, d] conflict, keep flow on (a, d))
    p4_base = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c", "d"],
        "conflicts": [["a", "c"], ["b", "c"], ["b", "d"]],
        "weights": {"a": 1.0, "b": 1.0, "c": 2.0, "d": 2.0},
        "budget": 1.0,
    }
    p4_res = _THEORY.solve(p4_base)
    p4_unsat = {**p4_base, **p4_res.formal_record}
    p4_unsat["unsat_certificate"]["flow_dict"] = {
        "a": {"d": 1.0},
        "b": {"c": 1.0},
        "c": {},
        "d": {},
    }
    assert verify(p4_unsat, name="non_conflict_flow", require_cert=True) is False

    # Invalid bipartition
    bad_bp = copy.deepcopy(valid_unsat)
    bad_bp["unsat_certificate"]["bipartition"] = [["a", "a"], ["b", "c", "d"]]
    assert verify(bad_bp, name="bad_bp", require_cert=True) is False


def test_verifier_rejects_mirror_duplicate_conflicts():
    spec = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b"],
        "conflicts": [["a", "b"], ["b", "a"]],
        "weights": {"a": 1.0, "b": 1.0},
        "budget": 1.0,
    }
    with pytest.raises(ValueError, match="duplicate conflict"):
        verify(spec)


def test_certifying_verifier_and_verifier_accept_canonical_semantics():
    canonical_sem = {
        "budget_inclusive": True,
        "conflicts_undirected": True,
        "cover_requirement": "at_least_one_endpoint_per_conflict",
    }
    sat_spec = {**_make_certified_sat_spec(), "semantics": canonical_sem}
    ok, reason = verify_candidate(sat_spec)
    assert ok is True, reason
    assert verify(sat_spec, name="canonical_sem", require_cert=True) is True


@pytest.mark.parametrize(
    "bad_semantics",
    [
        None,
        "bad",
        {"unknown_rule": True},
        {"budget_inclusive": False},
        {"budget_inclusive": 1},
        {"conflicts_undirected": False},
        {"cover_requirement": "both_endpoints"},
        {"cover_requirement": 1},
    ],
)
def test_semantics_rejection_across_verifiers(bad_semantics):
    sat_spec = {**_make_certified_sat_spec(), "semantics": bad_semantics}
    ok, reason = verify_candidate(sat_spec)
    assert ok is False
    assert "semantics" in reason

    with pytest.raises(ValueError, match="semantics"):
        verify(sat_spec, name="bad_sem")
