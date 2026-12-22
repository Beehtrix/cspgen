"""
Unit tests for theories/parallel_workflow_cover/solver_bf.py.

Three cases from plan step 7:
  - Regression pin: (2, ["A", "B"]) on fan-in spec
  - UNSAT twin (workers irrelevant): same alpha=2 regardless of workers field
  - n > BF_CAP: returns None (inconclusive)
"""

from theories.parallel_workflow_cover.solver_bf import BF_CAP, solve_bf


def test_regression_pin(regression_spec):
    result = solve_bf(regression_spec)
    assert result is not None
    alpha, antichain = result
    assert alpha == 2
    assert sorted(antichain) == ["A", "B"]


def test_unsat_twin_same_alpha(unsat_twin):
    result = solve_bf(unsat_twin)
    assert result is not None
    alpha, antichain = result
    assert alpha == 2
    assert sorted(antichain) == ["A", "B"]


def test_returns_none_for_large_n():
    entities = [str(i) for i in range(BF_CAP + 1)]
    spec = {"entities": entities, "dependencies": [], "workers": 1}
    assert solve_bf(spec) is None
