"""
End-to-end interlock test: unit 1 (pair_exclusion) -> unit 2 (critical_path_scheduling).

Active edge: u1:T1.2.Min_solution_steps -> u2:T2.2a.deadline
Regression pin: Wolf-Goat-Cabbage gives L_min=7. critical_path_scheduling fixture is a 7-step unit-duration
chain (critical path = 7). deadline=7 -> SAT; deadline=6 (offset=-1) -> UNSAT.

Direction 3 parametrized tests confirm the plumbing is not WGC-specific: a second pair_exclusion
instance (path-predation n=5, capacity=2) gives L_min=3, flowing into a 3-step critical_path_scheduling chain.
"""
import pytest

from theories.critical_path_scheduling.solver import CriticalPathTheory
from theories.interlock import InjectContract, UpstreamUnsatError, inject
from theories.pair_exclusion.solver import PairExclusionTheory


@pytest.fixture
def pair_exclusion_solver():
    return PairExclusionTheory()


@pytest.fixture
def critical_path_solver():
    return CriticalPathTheory()


_WGC = {
    "theory": "pair_exclusion",
    "objects": ["F", "W", "G", "C"],
    "escort": "F",
    "start": {"F": "L", "W": "L", "G": "L", "C": "L"},
    "goal": {"F": "R", "W": "R", "G": "R", "C": "R"},
    "predation": [["W", "G"], ["G", "C"]],
    "capacity": 1,
}

# 7-step unit-duration chain; critical_path_length = 7. deadline injected per test.
_critical_path_base = {
    "theory": "critical_path_scheduling",
    "entities": ["a", "b", "c", "d", "e", "f", "g"],
    "dependencies": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "e"], ["e", "f"], ["f", "g"]],
    "durations": {"a": 1, "b": 1, "c": 1, "d": 1, "e": 1, "f": 1, "g": 1},
}

# path_predation n=5 graph (path X-K-T-V, escort F), capacity=2 -> L_min=3.
# Uses a different graph family (path predation vs. bipartite WGC) to confirm
# the inject plumbing is not tied to WGC graph structure.
_path_predation_capacity_2 = {
    "theory": "pair_exclusion",
    "objects": ["F", "X", "K", "T", "V"],
    "escort": "F",
    "start": {"F": "L", "X": "L", "K": "L", "T": "L", "V": "L"},
    "goal": {"F": "R", "X": "R", "K": "R", "T": "R", "V": "R"},
    "predation": [["X", "K"], ["K", "T"], ["T", "V"]],
    "capacity": 2,
}

# 3-step unit-duration chain; critical_path_length = 3. Matches path_predation_capacity_2 L_min=3.
_critical_path_3step = {
    "theory": "critical_path_scheduling",
    "entities": ["a", "b", "c"],
    "dependencies": [["a", "b"], ["b", "c"]],
    "durations": {"a": 1, "b": 1, "c": 1},
}

_CONTRACT = InjectContract(
    from_port="u1:T1.2.Min_solution_steps",
    to_port="u2:T2.2a.deadline",
    from_record_key="L_min",
)


def test_pair_exclusion_regression_pin(pair_exclusion_solver):
    """Narrow pre-flight: confirm L_min=7 before interlock tests depend on it.

    Full pair_exclusion regression pin (N_paths, N_ord, certificate) lives in
    tests/theories/pair_exclusion/test_solver.py.
    """
    result = pair_exclusion_solver.solve(_WGC)
    assert result.sat
    assert result.formal_record["L_min"] == 7


def test_inject_sat(pair_exclusion_solver, critical_path_solver):
    """L_min=7 injected as deadline=7; critical_path_scheduling chain critical path=7 -> SAT."""
    pair_exclusion_result = pair_exclusion_solver.solve(_WGC)
    spec_2 = inject(pair_exclusion_result.formal_record, _CONTRACT, _critical_path_base)
    assert spec_2["deadline"] == 7
    critical_path_result = critical_path_solver.solve(spec_2)
    assert critical_path_result.sat
    assert critical_path_result.formal_record["critical_path_length"] == 7


def test_inject_unsat_via_offset(pair_exclusion_solver, critical_path_solver):
    """offset=-1 tightens deadline to L_min-1=6; critical path 7 > 6 -> UNSAT."""
    pair_exclusion_result = pair_exclusion_solver.solve(_WGC)
    tight = InjectContract("u1:T1.2.Min_solution_steps", "u2:T2.2a.deadline", offset=-1, from_record_key="L_min")
    spec_2 = inject(pair_exclusion_result.formal_record, tight, _critical_path_base)
    assert spec_2["deadline"] == 6
    critical_path_result = critical_path_solver.solve(spec_2)
    assert not critical_path_result.sat


def test_inject_affine_scaling(pair_exclusion_solver, critical_path_solver):
    """scale=2, offset=1 doubles L_min=3 to deadline=7, satisfying a 7-step chain."""
    pair_exclusion_result = pair_exclusion_solver.solve(_path_predation_capacity_2)
    assert pair_exclusion_result.formal_record["L_min"] == 3

    contract = InjectContract("u1:T1.2.Min_solution_steps", "u2:T2.2a.deadline", scale=2, offset=1, from_record_key="L_min")
    spec_2 = inject(pair_exclusion_result.formal_record, contract, _critical_path_base)
    assert spec_2["deadline"] == 7  # 3 * 2 + 1 = 7

    critical_path_result = critical_path_solver.solve(spec_2)
    assert critical_path_result.sat
    assert critical_path_result.formal_record["critical_path_length"] == 7


def test_inject_upstream_unsat_halts_pipeline(pair_exclusion_solver, wgc_unsat_spec):
    """When unit 1 is UNSAT, inject raises UpstreamUnsatError before unit 2 runs."""
    unsat_result = pair_exclusion_solver.solve(wgc_unsat_spec)
    assert not unsat_result.sat
    assert unsat_result.formal_record["L_min"] is None

    with pytest.raises(UpstreamUnsatError, match="SAT formal_record"):
        inject(unsat_result.formal_record, _CONTRACT, _critical_path_base)


def test_inject_none_l_min_raises_regardless_of_sat():
    """inject() raises UpstreamUnsatError when L_min is None regardless of sat flag.

    Constructs formal_record directly (bypassing the solver) to confirm the guard
    fires on value=None, not on any sat status field.
    """
    corrupted_record = {"L_min": None}
    with pytest.raises(UpstreamUnsatError, match="SAT formal_record"):
        inject(corrupted_record, _CONTRACT, _critical_path_base)


def test_inject_missing_port_key_raises():
    """inject() raises KeyError when from_port key is absent from formal_record."""
    with pytest.raises(KeyError, match="L_min"):
        inject({}, _CONTRACT, _critical_path_base)


# -- Direction 3: parametrized over varied pair_exclusion instances ------------------------

@pytest.mark.parametrize("pair_exclusion_spec,critical_path_base,expected_l_min", [
    (_WGC, _critical_path_base, 7),   # Wolf-Goat-Cabbage; bipartite predation graph; n=4
    (_path_predation_capacity_2, _critical_path_3step, 3),   # path-predation n=5, capacity=2; different graph family
])
def test_inject_sat_varied_instances(
    pair_exclusion_solver,
    critical_path_solver,
    pair_exclusion_spec,
    critical_path_base,
    expected_l_min,
):
    """
    inject plumbing holds across pair_exclusion instances with different graph structure and L_min.

    Both cases: pair_exclusion certifies L_min -> inject writes it as critical_path_scheduling deadline ->
    critical_path_scheduling SAT with critical_path_length == L_min (chain length matches deadline exactly).
    """
    pair_exclusion_result = pair_exclusion_solver.solve(pair_exclusion_spec)
    assert pair_exclusion_result.formal_record["L_min"] == expected_l_min

    spec_2 = inject(pair_exclusion_result.formal_record, _CONTRACT, critical_path_base)
    assert spec_2["deadline"] == expected_l_min

    critical_path_result = critical_path_solver.solve(spec_2)
    assert critical_path_result.sat
    assert critical_path_result.formal_record["critical_path_length"] == expected_l_min
