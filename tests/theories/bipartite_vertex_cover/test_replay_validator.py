"""
Unit tests for theories/bipartite_vertex_cover/replay_validator.py.

Goal: verify that validate_witness() accepts a genuine solver witness and
rejects tampered witnesses. Independent correctness check on the solver:
if validate_witness() rejects a model the solver called SAT, the solver
has a defect. Pure Python, no solver dependency in the validator itself.
"""

from typing import Any

import pytest

from theories.bipartite_vertex_cover.replay_validator import validate_witness
from theories.bipartite_vertex_cover.solver import BipartiteVertexCoverTheory

_THEORY = BipartiteVertexCoverTheory()


def test_valid_witness_accepted(k22_spec):
    result = _THEORY.solve(k22_spec)
    assert result.sat is True
    assert result.model is not None
    assert validate_witness(k22_spec, result.model) is True


def test_remove_vertex_from_cover_rejected(k22_spec):
    # Solver gives {a, b} or {c, d}; remove one vertex -> edge exposed
    result = _THEORY.solve(k22_spec)
    assert result.model is not None
    cover = list(result.model["cover"])
    # Remove one vertex from cover
    partial_model = {"cover": cover[1:]}
    assert validate_witness(k22_spec, partial_model) is False


def test_cover_exceeds_k_rejected(k22_spec):
    # Put all 4 vertices in cover but k=2 -> rejected by size check
    model = {"cover": ["a", "b", "c", "d"]}
    assert validate_witness(k22_spec, model) is False


def test_unknown_vertex_in_cover_rejected(k22_spec):
    model = {"cover": ["a", "GHOST"]}
    assert validate_witness(k22_spec, model) is False


def test_empty_cover_valid_when_no_edges():
    spec = {
        "theory": "bipartite_vertex_cover",
        "vertices": ["a", "b"],
        "edges": [],
        "k": 0,
    }
    model = {"cover": []}
    assert validate_witness(spec, model) is True


@pytest.mark.parametrize(
    "bad_model",
    [
        None,
        "not_a_dict",
        {},
        {"cover": None},
        {"cover": "ab"},
        {"cover": [[]]},
        {"cover": ["a", "a"]},
    ],
)
def test_malformed_model_rejected_without_raising(k22_spec, bad_model: Any):
    assert validate_witness(k22_spec, bad_model) is False
