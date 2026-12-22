"""
Unit tests for theories/bipartite_vertex_cover/prefilter.py.

Goal: verify that prefilter() accepts bipartite graphs (with optional
target_tau consistency check) and rejects non-bipartite graphs.
"""

from typing import Any

import pytest

from theories.bipartite_vertex_cover.prefilter import prefilter


def test_bipartite_no_target_tau():
    spec = {
        "vertices": ["a", "b", "c", "d"],
        "edges": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
    }
    assert prefilter(spec) is True


def test_bipartite_correct_target_tau():
    spec = {
        "vertices": ["a", "b", "c", "d"],
        "edges": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "target_tau": 2,
    }
    assert prefilter(spec) is True


def test_bipartite_wrong_target_tau():
    spec = {
        "vertices": ["a", "b", "c", "d"],
        "edges": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "target_tau": 1,
    }
    assert prefilter(spec) is False


def test_non_bipartite_triangle():
    # Triangle (K_3) is NOT bipartite
    spec = {
        "vertices": ["a", "b", "c"],
        "edges": [["a", "b"], ["b", "c"], ["a", "c"]],
    }
    assert prefilter(spec) is False


def test_missing_vertices_key_raises():
    spec = {"edges": [["a", "b"]]}
    with pytest.raises(KeyError):
        prefilter(spec)


def test_missing_edges_key_raises():
    spec = {"vertices": ["a", "b"]}
    with pytest.raises(KeyError):
        prefilter(spec)


@pytest.mark.parametrize(
    "bad_spec",
    [
        None,
        "not_a_dict",
        {"vertices": ["a"], "edges": []},
        {"vertices": ["a", "a"], "edges": []},
        {"vertices": [["a"], "b"], "edges": []},
        {"vertices": ["a", "b"], "edges": [[{}, "b"]]},
        {"vertices": ["a", "b"], "edges": [["a", "GHOST"]]},
        {"vertices": ["a", "b"], "edges": [["a", "a"]]},
        {"vertices": ["a", "b"], "edges": [["a", "b"], ["a", "b"]]},
        {"vertices": ["a", "b"], "edges": [["a", "b"], ["b", "a"]]},
        {"vertices": ["a", "b"], "edges": [["a", "b"]], "target_tau": True},
        {"vertices": ["a", "b"], "edges": [["a", "b"]], "target_tau": False},
    ],
)
def test_malformed_inputs_return_false_without_raising(bad_spec: Any):
    assert prefilter(bad_spec) is False
