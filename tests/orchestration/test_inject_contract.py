"""
Contract tests for inject() and InjectContract.

Direction 1: arithmetic, key handling, immutability.
Direction 2: UNSAT upstream guard.
Direction 3: ceiling division property proof.

Each test pins one contract decision from the stress-test review. See module docstring
in theories/interlock.py for the full contract statement.
"""
import math
import random

import pytest

from theories.interlock import InjectContract, UpstreamUnsatError, inject
from theories.pair_exclusion.solver import PairExclusionTheory
from theories.weighted_exclusion.solver import WeightedExclusionTheory

_pair_exclusion_theory = PairExclusionTheory()
_weighted_exclusion_theory = WeightedExclusionTheory()

# Minimal source record reused across arithmetic tests.
_SRC = {"L_min": 7, "N_paths": 2, "tau": 1}  # arbitrary value; arithmetic tests only
_C   = InjectContract("u1:T1.2.Min_solution_steps", "u2:T2.2a.deadline", from_record_key="L_min")


# -- Direction 1: arithmetic ----------------------------------------------------


def test_inject_contract_default_construction():
    """InjectContract defaults: scale=1, offset=0."""
    c = InjectContract("u1:T1.2.L_min", "u2:T2.2a.deadline")
    assert c.scale == 1
    assert c.offset == 0


def test_inject_identity():
    """scale=1, offset=0 is the identity transform."""
    result = inject(_SRC, _C, {})
    assert result["deadline"] == 7


def test_inject_scale():
    """scale=2 doubles the source value."""
    c = InjectContract("u1:T1.2.Min_solution_steps", "u2:T2.2a.deadline", scale=2, from_record_key="L_min")
    result = inject(_SRC, c, {})
    assert result["deadline"] == 14


def test_inject_offset_positive():
    """Positive offset adds headroom."""
    c = InjectContract("u1:T1.2.Min_solution_steps", "u2:T2.2a.deadline", offset=3, from_record_key="L_min")
    result = inject(_SRC, c, {})
    assert result["deadline"] == 10


def test_inject_offset_tightest_valid():
    """offset=-6 with L_min=7 produces deadline=1 - exactly at critical_path_scheduling minimum."""
    c = InjectContract("u1:T1.2.Min_solution_steps", "u2:T2.2a.deadline", offset=-6, from_record_key="L_min")
    result = inject(_SRC, c, {})
    assert result["deadline"] == 1


def test_inject_scale_zero_produces_offset():
    """
    scale=0 produces deadline=offset (0 by default).

    Contract decision: inject does NOT enforce downstream validity. deadline=0
    violates critical_path_scheduling's deadline >= 1 constraint - that is the caller's responsibility.
    This test pins the boundary value, not critical_path_scheduling behaviour.
    """
    c = InjectContract("u1:T1.2.Min_solution_steps", "u2:T2.2a.deadline", scale=0, from_record_key="L_min")
    result = inject(_SRC, c, {})
    assert result["deadline"] == 0


def test_inject_scale_negative_produces_negative_value():
    """inject() does not guard scale<0; that guard lives in validate_inline_edge_list()."""
    c = InjectContract("u1:T1.2.Min_solution_steps", "u2:T2.2a.deadline", scale=-1, from_record_key="L_min")
    result = inject(_SRC, c, {})
    assert result["deadline"] == -7  # scale * 7 + 0


# -- Direction 1: key handling --------------------------------------------------


def test_inject_missing_key_raises_key_error():
    """KeyError when the extracted from_key is absent in source_record."""
    with pytest.raises(KeyError, match="not in source_record"):
        inject({}, _C, {})


def test_inject_from_record_key_override():
    """
    from_record_key explicitly overrides the default from_port tail extraction.

    Pins the alias resolution mechanism: port name in Macro-DAG is 'Order',
    but solver emits internal formal_record key 'ordering'.
    """
    contract_with_alias = InjectContract(
        from_port="u1:T2.2a.Order",
        to_port="u2:T2.1.dependencies",
        from_record_key="Order",
    )
    result = inject({"Order": 42}, contract_with_alias, {})
    assert result["dependencies"] == 42


def test_inject_from_record_key_missing_raises_key_error_with_alias_name():
    """KeyError cites the overridden alias key when it is missing from source_record."""
    contract_with_alias = InjectContract(
        from_port="u1:T2.2a.Order",
        to_port="u2:T2.1.dependencies",
        from_record_key="Order",
    )
    with pytest.raises(KeyError, match="not in source_record"):
        inject({}, contract_with_alias, {})


def test_inject_none_value_raises_upstream_unsat_error():
    """
    UpstreamUnsatError when source_record[from_key] is None.

    Contract decision: inject guards against None explicitly rather than letting
    Python raise an unhelpful TypeError from scale * None. None is the sentinel
    value solvers write for certified outputs on the UNSAT path. UpstreamUnsatError
    is a ValueError subclass - existing except ValueError catch sites are unaffected.
    """
    with pytest.raises(UpstreamUnsatError, match="SAT formal_record"):
        inject({"L_min": None}, _C, {})


# -- Direction 1: immutability --------------------------------------------------


def test_inject_does_not_mutate_source_record():
    """inject() is pure: source_record is unchanged after the call."""
    src = {"L_min": 7, "extra": "x"}
    inject(src, _C, {})
    assert src == {"L_min": 7, "extra": "x"}


def test_inject_does_not_mutate_target_spec():
    """inject() is pure: target_spec is unchanged after the call."""
    target = {"entities": ["a"], "other": 99}
    inject(_SRC, _C, target)
    assert target == {"entities": ["a"], "other": 99}


def test_inject_overwrites_existing_key_in_target():
    """When target_spec already contains to_key, inject overwrites it."""
    target = {"deadline": 99, "entities": ["a"]}
    result = inject(_SRC, _C, target)
    assert result["deadline"] == 7
    assert result["entities"] == ["a"]


# -- Direction 2: UNSAT upstream (end-to-end guard) ----------------------------


@pytest.mark.parametrize("bad_value", ["7", float("nan"), float("inf")])
def test_inject_non_integer_value_raises_value_error(bad_value):
    """ValueError when source_record[from_key] is non-numeric or non-finite."""
    with pytest.raises(ValueError, match="finite"):
        inject({"L_min": bad_value}, _C, {})


def test_inject_bool_value_raises_value_error():
    """ValueError when source_record[from_key] is a bool (bool is a subclass of int in Python)."""
    with pytest.raises(ValueError, match="finite"):
        inject({"L_min": True}, _C, {})


def test_inject_float_value_succeeds():
    """inject() accepts finite float values (e.g. T1.2b Cut_weight)."""
    c = InjectContract(
        "u1:T1.2b.Cut_weight",
        "u2:T1.2b.budget",
        scale=1,
        offset=0,
        from_record_key="Cut_weight",
    )
    result = inject({"Cut_weight": 2.5}, c, {})
    assert result["budget"] == 2.5


def test_inject_unsat_weighted_exclusion_raises_upstream_unsat_error():
    """Real UNSAT WeightedExclusionTheory().solve() emits Cut_weight: None -> UpstreamUnsatError."""
    unsat_spec = {
        "theory": "weighted_exclusion",
        "entities": ["a", "b", "c", "d"],
        "conflicts": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "weights": {"a": 1, "b": 1, "c": 1, "d": 1},
        "budget": 1.0,
    }
    result = _weighted_exclusion_theory.solve(unsat_spec)
    assert not result.sat
    assert result.formal_record is not None
    assert result.formal_record["Cut_weight"] is None
    c = InjectContract(
        "u1:T1.2b.Cut_weight",
        "u2:T1.2b.budget",
        from_record_key="Cut_weight",
    )
    with pytest.raises(UpstreamUnsatError, match="SAT formal_record"):
        inject(result.formal_record, c, {})


def test_unsat_pair_exclusion_formal_record_has_none_lmin(wgc_unsat_spec):
    """Pin that pair_exclusion UNSAT sets formal_record['L_min'] to None (not absent, not 0)."""
    result = _pair_exclusion_theory.solve(wgc_unsat_spec)
    assert not result.sat
    assert "L_min" in result.formal_record
    assert result.formal_record["L_min"] is None


def test_inject_unsat_pair_exclusion_upstream_raises_upstream_unsat_error(wgc_unsat_spec):
    """
    inject raises UpstreamUnsatError when called with an UNSAT pair_exclusion formal_record.

    This is the end-to-end confirmation that the None guard fires on the actual
    pipeline output, not just a hand-crafted {'L_min': None} dict.
    """
    result = _pair_exclusion_theory.solve(wgc_unsat_spec)
    with pytest.raises(UpstreamUnsatError, match="SAT formal_record"):
        inject(result.formal_record, _C, {})


# -- Direction 3: ceiling division property proof -------------------------------


def test_ceiling_division_sat_unsat_boundary():
    """
    Property: pure-integer ceiling inversion maintains SAT/UNSAT boundary across
    10,000 random (scale, offset, k_star) configurations.

    Proves three invariants simultaneously:
      1. (k_star - offset + scale - 1) // scale == math.ceil((k_star - offset) / scale)
      2. forward(x_star) >= k_star  (SAT lower bound)
      3. forward(x_star - 1) < k_star  (UNSAT strict bound)

    Uses the real inject() and InjectContract - not a simulation. Any change to the
    forward transform or key extraction that breaks these invariants fails this test.
    """
    rng = random.Random(42)
    for _ in range(10_000):
        k_star = rng.randint(-1000, 1000)
        scale  = rng.randint(1, 100)
        offset = rng.randint(-500, 500)

        c = InjectContract("u.out", "u.in", scale=scale, offset=offset, from_record_key="out")

        x_star = (k_star - offset + scale - 1) // scale

        assert x_star == math.ceil((k_star - offset) / scale), (
            f"Integer ceil mismatch at scale={scale}, offset={offset}, k*={k_star}"
        )

        y_sat   = inject({"out": x_star},     c, {})["in"]
        y_unsat = inject({"out": x_star - 1}, c, {})["in"]

        assert y_sat   >= k_star, f"SAT bound failed: y={y_sat} < k*={k_star}"
        assert y_unsat <  k_star, f"UNSAT bound failed: y={y_unsat} >= k*={k_star}"
