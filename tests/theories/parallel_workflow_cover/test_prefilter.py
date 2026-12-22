"""
Unit tests for theories/parallel_workflow_cover/prefilter.py.

Covers: acyclic DAG accepted; cyclic graph rejected; workers<1 rejected;
structural rejects (empty entities, ghost node, self-loop, duplicates).
"""

from theories.parallel_workflow_cover.prefilter import prefilter

_FAN_IN = {
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "C"], ["B", "C"]],
    "workers": 2,
}

_CYCLE_3 = {
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"], ["C", "A"]],
    "workers": 2,
}


# ---------------------------------------------------------------------------
# Accepts
# ---------------------------------------------------------------------------

def test_accepts_regression_spec(regression_spec):
    assert prefilter(regression_spec) is True


def test_accepts_fan_in():
    assert prefilter(_FAN_IN) is True


def test_accepts_empty_dependencies():
    spec = {"entities": ["A", "B"], "dependencies": [], "workers": 1}
    assert prefilter(spec) is True


def test_accepts_chain():
    spec = {
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "B"], ["B", "C"]],
        "workers": 1,
    }
    assert prefilter(spec) is True


# ---------------------------------------------------------------------------
# Rejects - cyclic graph
# ---------------------------------------------------------------------------

def test_rejects_cyclic_graph():
    assert prefilter(_CYCLE_3) is False


def test_rejects_two_node_cycle():
    spec = {"entities": ["A", "B"], "dependencies": [["A", "B"], ["B", "A"]], "workers": 1}
    assert prefilter(spec) is False


def test_rejects_self_loop():
    spec = {"entities": ["A", "B"], "dependencies": [["A", "A"]], "workers": 2}
    assert prefilter(spec) is False


# ---------------------------------------------------------------------------
# Rejects - workers < 1
# ---------------------------------------------------------------------------

def test_rejects_workers_zero():
    spec = {"entities": ["A", "B", "C"], "dependencies": [["A", "C"], ["B", "C"]], "workers": 0}
    assert prefilter(spec) is False


def test_rejects_workers_negative():
    spec = {"entities": ["A", "B", "C"], "dependencies": [["A", "C"], ["B", "C"]], "workers": -1}
    assert prefilter(spec) is False


def test_rejects_workers_bool():
    spec = {"entities": ["A", "B", "C"], "dependencies": [["A", "C"], ["B", "C"]], "workers": True}
    assert prefilter(spec) is False


# ---------------------------------------------------------------------------
# Rejects - structural
# ---------------------------------------------------------------------------

def test_rejects_empty_entities():
    assert prefilter({"entities": [], "dependencies": [], "workers": 1}) is False


def test_rejects_ghost_node_in_dependency():
    spec = {"entities": ["A", "B"], "dependencies": [["A", "Z"]], "workers": 2}
    assert prefilter(spec) is False


def test_rejects_duplicate_entities():
    spec = {"entities": ["A", "A", "B"], "dependencies": [], "workers": 2}
    assert prefilter(spec) is False
