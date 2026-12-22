"""
Unit tests for theories/parallel_workflow_cover/solver.py.

Three outcome paths:
  SAT              -- regression pin (A->C, B->C, workers=2); alpha=2, chain_cover has 2 chains
  UNSAT-budget     -- unsat_twin (same graph, workers=1); antichain of size 2 is the certificate
  UNSAT-structural -- back-edge added to regression_spec; cycle certificate returned

target_threshold: cached antichain_size returned after solve(); raises before solve().
"""

import pytest

from theories.parallel_workflow_cover.solver import ParallelWorkflowCoverTheory


@pytest.fixture
def theory():
    return ParallelWorkflowCoverTheory()


# ---------------------------------------------------------------------------
# SAT path
# ---------------------------------------------------------------------------

def test_regression_pin_sat(theory, regression_spec):
    result = theory.solve(regression_spec)
    assert result.sat is True
    assert result.formal_record["Antichain_size"] == 2
    assert result.formal_record["Antichain_members"] == ["A", "B"]
    chain_cover = result.formal_record["Chain_cover"]
    assert len(chain_cover) == 2
    assert result.formal_record["unsat_certificate"] is None
    assert result.model is not None


def test_sat_chain_cover_partitions_entities(theory, regression_spec):
    result = theory.solve(regression_spec)
    assert result.sat is True
    cover = result.formal_record["Chain_cover"]
    all_members = [v for chain in cover for v in chain]
    assert sorted(all_members) == sorted(regression_spec["entities"])


def test_sat_model_contains_chain_cover_and_ordering(theory, regression_spec):
    result = theory.solve(regression_spec)
    assert result.sat is True
    assert result.model is not None
    assert "chain_cover" in result.model
    assert "Order" in result.model
    assert sorted(result.model["Order"]) == sorted(regression_spec["entities"])


def test_sat_certificate_present(theory, regression_spec):
    result = theory.solve(regression_spec)
    sc = result.formal_record.get("sat_certificate")
    assert sc is not None
    assert sc["type"] == "chain_cover"


# ---------------------------------------------------------------------------
# UNSAT-budget path
# ---------------------------------------------------------------------------

def test_unsat_twin_budget_exceeded(theory, unsat_twin):
    result = theory.solve(unsat_twin)
    assert result.sat is False
    assert result.model is None
    assert result.formal_record["unsat_reason"] == "budget_exceeded"
    assert result.formal_record["Antichain_members"] == ["A", "B"]
    cert = result.formal_record["unsat_certificate"]
    assert cert is not None
    assert cert["type"] == "antichain"


def test_unsat_twin_chain_cover_is_none(theory, unsat_twin):
    result = theory.solve(unsat_twin)
    assert result.formal_record["Chain_cover"] is None
    assert result.formal_record["Order"] is None


def test_unsat_twin_antichain_size_emitted(theory, unsat_twin):
    # Antichain_size is emitted even on UNSAT-budget
    result = theory.solve(unsat_twin)
    assert result.formal_record["Antichain_size"] == 2


# ---------------------------------------------------------------------------
# UNSAT-structural (cycle) path
# ---------------------------------------------------------------------------

def test_structural_unsat_cycle(theory, regression_spec):
    cyclic_spec = dict(regression_spec)
    cyclic_spec["dependencies"] = list(regression_spec["dependencies"]) + [["C", "A"]]
    result = theory.solve(cyclic_spec)
    assert result.sat is False
    assert result.model is None
    assert result.formal_record["unsat_reason"] == "cycle"
    cert = result.formal_record["unsat_certificate"]
    assert cert is not None
    assert "cycle" in cert


def test_structural_unsat_all_fields_none_except_unsat(theory, regression_spec):
    cyclic_spec = dict(regression_spec,
                       dependencies=list(regression_spec["dependencies"]) + [["C", "A"]])
    result = theory.solve(cyclic_spec)
    assert result.formal_record["Antichain_size"] is None
    assert result.formal_record["Antichain_members"] is None
    assert result.formal_record["Chain_cover"] is None
    assert result.formal_record["Order"] is None


# ---------------------------------------------------------------------------
# target_threshold
# ---------------------------------------------------------------------------

def test_target_threshold_after_solve(regression_spec):
    theory = ParallelWorkflowCoverTheory()
    theory.solve(regression_spec)
    assert theory.target_threshold("workers") == 2


def test_target_threshold_raises_before_solve():
    fresh = ParallelWorkflowCoverTheory()
    with pytest.raises(ValueError, match="solve"):
        fresh.target_threshold("workers")


def test_target_threshold_wrong_port(regression_spec):
    theory = ParallelWorkflowCoverTheory()
    theory.solve(regression_spec)
    with pytest.raises(NotImplementedError):
        theory.target_threshold("deadline")
