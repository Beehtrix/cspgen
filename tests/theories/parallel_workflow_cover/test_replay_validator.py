"""
Unit tests for theories/parallel_workflow_cover/replay_validator.py.

Covers: accept genuine solver witness; reject missing entity, duplicate entity,
no-path consecutive pair, cover exceeds workers; spec defect raises.
"""

import pytest

from theories.parallel_workflow_cover.replay_validator import replay_validator
from theories.parallel_workflow_cover.solver import ParallelWorkflowCoverTheory


def _make_fan_in():
    return {
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "C"], ["B", "C"]],
        "workers": 2,
    }


# ---------------------------------------------------------------------------
# Accepts
# ---------------------------------------------------------------------------

def test_accepts_solver_witness(regression_spec):
    result = ParallelWorkflowCoverTheory().solve(regression_spec)
    assert result.sat is True
    assert result.model is not None
    assert replay_validator(regression_spec, result.model) is True


def test_accepts_explicit_valid_cover():
    assert replay_validator(_make_fan_in(), {"chain_cover": [["A", "C"], ["B"]]}) is True


def test_accepts_single_chain_total_order():
    spec = {
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "B"], ["B", "C"]],
        "workers": 1,
    }
    assert replay_validator(spec, {"chain_cover": [["A", "B", "C"]]}) is True


def test_accepts_singleton_chains():
    # Disconnected entities, each in its own chain
    spec = {"entities": ["X", "Y"], "dependencies": [], "workers": 2}
    assert replay_validator(spec, {"chain_cover": [["X"], ["Y"]]}) is True


# ---------------------------------------------------------------------------
# Rejects - entity coverage failures
# ---------------------------------------------------------------------------

def test_rejects_missing_entity_in_cover():
    # B is absent from all chains
    assert replay_validator(_make_fan_in(), {"chain_cover": [["A", "C"]]}) is False


def test_rejects_entity_in_two_chains():
    # C appears in both chains
    assert replay_validator(_make_fan_in(), {"chain_cover": [["A", "C"], ["B", "C"]]}) is False


def test_rejects_extra_entity_not_in_spec():
    # D is not declared in entities
    assert replay_validator(_make_fan_in(), {"chain_cover": [["A", "C"], ["B"], ["D"]]}) is False


# ---------------------------------------------------------------------------
# Rejects - path failures
# ---------------------------------------------------------------------------

def test_rejects_consecutive_pair_no_path():
    # A->B has no directed path in fan-in spec (only A->C and B->C exist)
    assert replay_validator(_make_fan_in(), {"chain_cover": [["A", "B"], ["C"]]}) is False


def test_rejects_reverse_direction():
    spec = {"entities": ["A", "B"], "dependencies": [["A", "B"]], "workers": 1}
    assert replay_validator(spec, {"chain_cover": [["B", "A"]]}) is False


# ---------------------------------------------------------------------------
# Rejects - budget failures
# ---------------------------------------------------------------------------

def test_rejects_cover_exceeds_workers():
    spec = {"entities": ["A", "B", "C"], "dependencies": [["A", "C"], ["B", "C"]], "workers": 1}
    assert replay_validator(spec, {"chain_cover": [["A", "C"], ["B"]]}) is False


# ---------------------------------------------------------------------------
# Spec defects raise
# ---------------------------------------------------------------------------

def test_missing_workers_key_raises():
    with pytest.raises(KeyError):
        replay_validator(
            {"entities": ["A", "B"], "dependencies": []},
            {"chain_cover": [["A"], ["B"]]},
        )
