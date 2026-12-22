"""
Unit tests for theories/critical_path_scheduling/prefilter.py.

Verifies that prefilter() accepts valid DAG specs with correct duration and
deadline fields, and rejects specs that are structurally invalid, cyclic,
missing durations, have zero durations, have deadline=0, or reference ghost nodes.
"""


from theories.critical_path_scheduling.prefilter import prefilter

# ---------------------------------------------------------------------------
# Shared inline specs
# ---------------------------------------------------------------------------

_CHAIN_3 = {
    "theory": "critical_path_scheduling",
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"]],
    "durations": {"A": 3, "B": 4, "C": 2},
    "deadline": 9,
}

_CYCLE_3 = {
    "theory": "critical_path_scheduling",
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"], ["C", "A"]],
    "durations": {"A": 1, "B": 1, "C": 1},
    "deadline": 5,
}


# ---------------------------------------------------------------------------
# Accepts
# ---------------------------------------------------------------------------

def test_accepts_regression_spec(regression_spec):
    assert prefilter(regression_spec) is True


def test_accepts_inline_chain_3():
    assert prefilter(_CHAIN_3) is True


def test_accepts_empty_dependencies():
    spec = {
        "entities": ["A", "B", "C"],
        "dependencies": [],
        "durations": {"A": 1, "B": 2, "C": 3},
        "deadline": 3,
    }
    assert prefilter(spec) is True


def test_accepts_single_entity_no_deps():
    spec = {
        "entities": ["V"],
        "dependencies": [],
        "durations": {"V": 3},
        "deadline": 3,
    }
    assert prefilter(spec) is True


def test_accepts_diamond():
    spec = {
        "entities": ["A", "B", "C", "D"],
        "dependencies": [["A", "B"], ["A", "C"], ["B", "D"], ["C", "D"]],
        "durations": {"A": 2, "B": 5, "C": 1, "D": 2},
        "deadline": 9,
    }
    assert prefilter(spec) is True


def test_accepts_transitive_closure_edges():
    # A->B, B->C, A->C - redundant edge but still a DAG
    spec = {
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "B"], ["B", "C"], ["A", "C"]],
        "durations": {"A": 1, "B": 1, "C": 1},
        "deadline": 3,
    }
    assert prefilter(spec) is True


def test_accepts_deadline_equals_critical_path():
    # deadline == CP (tightest feasible SAT twin) - boundary condition
    assert prefilter(_CHAIN_3) is True  # CP=9, deadline=9


# ---------------------------------------------------------------------------
# Rejects - structural
# ---------------------------------------------------------------------------

def test_rejects_cyclic_graph():
    assert prefilter(_CYCLE_3) is False


def test_rejects_two_node_cycle():
    spec = {
        "entities": ["A", "B"],
        "dependencies": [["A", "B"], ["B", "A"]],
        "durations": {"A": 1, "B": 1},
        "deadline": 2,
    }
    assert prefilter(spec) is False


def test_rejects_self_loop():
    spec = {
        "entities": ["A", "B"],
        "dependencies": [["A", "A"]],
        "durations": {"A": 1, "B": 1},
        "deadline": 2,
    }
    assert prefilter(spec) is False


def test_rejects_cycle_embedded_in_larger_graph():
    spec = {
        "entities": ["A", "B", "C", "D"],
        "dependencies": [["A", "B"], ["B", "C"], ["C", "A"], ["D", "A"]],
        "durations": {"A": 1, "B": 1, "C": 1, "D": 1},
        "deadline": 5,
    }
    assert prefilter(spec) is False


# ---------------------------------------------------------------------------
# Rejects - missing or invalid duration
# ---------------------------------------------------------------------------

def test_rejects_missing_duration_entry():
    # entity C has no duration
    spec = {
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "B"]],
        "durations": {"A": 2, "B": 3},
        "deadline": 5,
    }
    assert prefilter(spec) is False


def test_rejects_extra_duration_entry():
    # durations has D which is not in entities
    spec = {
        "entities": ["A", "B"],
        "dependencies": [["A", "B"]],
        "durations": {"A": 2, "B": 3, "D": 1},
        "deadline": 5,
    }
    assert prefilter(spec) is False


def test_rejects_duration_zero():
    spec = {
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "B"], ["B", "C"]],
        "durations": {"A": 3, "B": 0, "C": 2},
        "deadline": 5,
    }
    assert prefilter(spec) is False


def test_rejects_duration_negative():
    spec = {
        "entities": ["A", "B"],
        "dependencies": [["A", "B"]],
        "durations": {"A": -1, "B": 2},
        "deadline": 2,
    }
    assert prefilter(spec) is False


# ---------------------------------------------------------------------------
# Rejects - invalid deadline
# ---------------------------------------------------------------------------

def test_rejects_deadline_zero():
    spec = {
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "B"], ["B", "C"]],
        "durations": {"A": 3, "B": 4, "C": 2},
        "deadline": 0,
    }
    assert prefilter(spec) is False


def test_rejects_deadline_missing():
    # spec.get("deadline", 0) -> 0 -> < 1 -> False
    spec = {
        "entities": ["A", "B"],
        "dependencies": [["A", "B"]],
        "durations": {"A": 1, "B": 1},
    }
    assert prefilter(spec) is False


# ---------------------------------------------------------------------------
# Rejects - ghost nodes
# ---------------------------------------------------------------------------

def test_rejects_ghost_node_in_dependency():
    # edge references "Z" which is not in entities
    spec = {
        "entities": ["A", "B"],
        "dependencies": [["A", "Z"]],
        "durations": {"A": 1, "B": 1},
        "deadline": 2,
    }
    assert prefilter(spec) is False


# ---------------------------------------------------------------------------
# Rejects - empty entities
# ---------------------------------------------------------------------------

def test_rejects_empty_entities():
    spec = {
        "entities": [],
        "dependencies": [],
        "durations": {},
        "deadline": 1,
    }
    assert prefilter(spec) is False


def test_accepts_canonical_semantics_and_rejects_bad_semantics():
    assert prefilter({
        **_CHAIN_3,
        "semantics": {
            "dependency_direction": "finish_to_start",
            "deadline_inclusive": True,
            "unlimited_parallelism": True,
        },
    }) is True
    assert prefilter({**_CHAIN_3, "semantics": {"deadline_inclusive": False}}) is False
    assert prefilter({**_CHAIN_3, "semantics": {"unknown": True}}) is False
    assert prefilter({**_CHAIN_3, "deadline": True}) is False
    assert prefilter({**_CHAIN_3, "durations": {"A": True, "B": 4, "C": 2}}) is False
    assert prefilter({**_CHAIN_3, "entities": [[]], "durations": {}}) is False
    assert prefilter({**_CHAIN_3, "dependencies": [[{}, "B"]]}) is False
