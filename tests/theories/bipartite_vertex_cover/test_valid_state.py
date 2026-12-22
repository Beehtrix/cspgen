"""
Unit tests for theories/bipartite_vertex_cover/valid_state.py.

Goal: verify that valid_state() correctly accepts and rejects candidate
vertex cover assignments. Pure Python, no solver dependency.
"""

from theories.bipartite_vertex_cover.valid_state import valid_state


def test_cover_ab_valid_k22():
    # K_{2,2} spec; cover {a,b} covers all edges
    spec = {
        "vertices": ["a", "b", "c", "d"],
        "edges": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "k": 2,
    }
    state = {"a": True, "b": True, "c": False, "d": False}
    assert valid_state(spec, state) is True


def test_cover_cd_valid_k22():
    spec = {
        "vertices": ["a", "b", "c", "d"],
        "edges": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "k": 2,
    }
    state = {"a": False, "b": False, "c": True, "d": True}
    assert valid_state(spec, state) is True


def test_cover_a_only_invalid_k22():
    # Only a is in cover; edge b-c is not covered
    spec = {
        "vertices": ["a", "b", "c", "d"],
        "edges": [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]],
        "k": 2,
    }
    state = {"a": True, "b": False, "c": False, "d": False}
    assert valid_state(spec, state) is False


def test_empty_cover_invalid_when_edges_exist():
    spec = {
        "vertices": ["a", "b"],
        "edges": [["a", "b"]],
        "k": 1,
    }
    state = {"a": False, "b": False}
    assert valid_state(spec, state) is False


def test_empty_cover_valid_when_no_edges():
    spec = {
        "vertices": ["a", "b"],
        "edges": [],
        "k": 0,
    }
    state = {"a": False, "b": False}
    assert valid_state(spec, state) is True
