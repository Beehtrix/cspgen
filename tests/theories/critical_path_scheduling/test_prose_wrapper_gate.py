"""
Prose wrapper equivalence gate tests for critical_path_scheduling (T2.2a).

Validates that equivalence_check reliably gates simulated LLM extraction
outputs before the prose wrapper is built.

Uses canonical catalog entries as originals. Hand-crafted extractors simulate
what an LLM might produce after reading a prose puzzle description - both
valid (semantically equivalent) and erroneous (partial-order-changing, wrong
durations, wrong deadline) outputs.

Gate rule: accept iff both specs encode the same partial order, the same
durations per step, and the same deadline. Naming drift (renamed entities)
is an explicit out-of-scope assumption; names are semantically meaningful.

T2.2a differs from T2.1: two additional scalar fields (durations, deadline)
must survive extraction. Wrong duration or wrong deadline must be rejected even
when the dependency graph is structurally identical.
"""

import copy
import json
from pathlib import Path

import networkx as nx
import pytest

from theories.critical_path_scheduling.solver import CriticalPathTheory

_THEORY = CriticalPathTheory()

_CATALOG = json.loads(
    (Path(__file__).parent / "../../../catalogs/critical_path_scheduling/canonical.json")
    .resolve()
    .read_text()
)


def _spec(entry: dict) -> dict:
    return {
        "entities": entry["entities"],
        "dependencies": entry["dependencies"],
        "durations": entry["durations"],
        "deadline": entry["deadline"],
    }


# -- hand-crafted extractors ---------------------------------------------------


def _transitive_closure_extractor(spec: dict) -> dict:
    """Adds all implied edges (transitive closure). LLMs often state 'A before C'
    even when A->B->C already implies it - simulates that over-specification."""
    G = nx.DiGraph()
    G.add_nodes_from(spec["entities"])
    G.add_edges_from(spec["dependencies"])
    TC = nx.transitive_closure(G)
    return {
        "entities": list(spec["entities"]),
        "dependencies": [[u, v] for u, v in TC.edges()],
        "durations": dict(spec["durations"]),
        "deadline": spec["deadline"],
    }


def _reordered_deps_extractor(spec: dict) -> dict:
    """Reverses the dependency list. LLMs do not guarantee consistent list order
    when enumerating constraints; order must not affect equivalence."""
    return {
        "entities": list(spec["entities"]),
        "dependencies": list(reversed(spec["dependencies"])),
        "durations": dict(spec["durations"]),
        "deadline": spec["deadline"],
    }


def _dropped_entity_extractor(spec: dict) -> dict:
    """Drops the last entity and all edges referencing it. Simulates an LLM
    that omits one step entirely when reconstructing the spec from prose."""
    dropped = spec["entities"][-1]
    remaining = spec["entities"][:-1]
    return {
        "entities": remaining,
        "dependencies": [
            [a, b] for a, b in spec["dependencies"]
            if a != dropped and b != dropped
        ],
        "durations": {v: spec["durations"][v] for v in remaining},
        "deadline": spec["deadline"],
    }


def _flipped_edge_extractor(spec: dict) -> dict:
    """Reverses the first dependency edge. Simulates misreading 'A before B'
    as 'B before A' - a structural ordering error, not a naming error."""
    deps = copy.deepcopy(spec["dependencies"])
    if deps:
        deps[0] = [deps[0][1], deps[0][0]]
    return {
        "entities": list(spec["entities"]),
        "dependencies": deps,
        "durations": dict(spec["durations"]),
        "deadline": spec["deadline"],
    }


def _wrong_duration_extractor(spec: dict) -> dict:
    """Increments the first entity's duration by 1. Simulates an LLM that
    misreads or approximates a numeric duration value from prose."""
    durations = dict(spec["durations"])
    first = spec["entities"][0]
    durations[first] = durations[first] + 1
    return {
        "entities": list(spec["entities"]),
        "dependencies": [list(d) for d in spec["dependencies"]],
        "durations": durations,
        "deadline": spec["deadline"],
    }


def _wrong_deadline_extractor(spec: dict) -> dict:
    """Increments the deadline by 1. Simulates an LLM that misreads the
    deadline constraint from a prose description."""
    return {
        "entities": list(spec["entities"]),
        "dependencies": [list(d) for d in spec["dependencies"]],
        "durations": dict(spec["durations"]),
        "deadline": spec["deadline"] + 1,
    }


# -- acceptance: gate must pass valid extractions ------------------------------


@pytest.mark.parametrize("entry", _CATALOG, ids=[e["name"] for e in _CATALOG])
def test_gate_accepts_transitive_closure_extraction(entry):
    original = _spec(entry)
    extracted = _transitive_closure_extractor(original)
    assert _THEORY.equivalence_check(original, extracted) is True


@pytest.mark.parametrize("entry", _CATALOG, ids=[e["name"] for e in _CATALOG])
def test_gate_accepts_reordered_deps_extraction(entry):
    original = _spec(entry)
    extracted = _reordered_deps_extractor(original)
    assert _THEORY.equivalence_check(original, extracted) is True


# -- rejection: gate must block erroneous extractions -------------------------


@pytest.mark.parametrize("entry", _CATALOG, ids=[e["name"] for e in _CATALOG])
def test_gate_rejects_dropped_entity(entry):
    original = _spec(entry)
    extracted = _dropped_entity_extractor(original)
    assert _THEORY.equivalence_check(original, extracted) is False


@pytest.mark.parametrize(
    "entry",
    [e for e in _CATALOG if e["dependencies"]],
    ids=[e["name"] for e in _CATALOG if e["dependencies"]],
)
def test_gate_rejects_flipped_edge(entry):
    original = _spec(entry)
    extracted = _flipped_edge_extractor(original)
    # Flipping one edge in a DAG cannot create a cycle here (no return path),
    # so transitive_reduction runs cleanly - gate rejects on edge-set mismatch.
    assert _THEORY.equivalence_check(original, extracted) is False


@pytest.mark.parametrize("entry", _CATALOG, ids=[e["name"] for e in _CATALOG])
def test_gate_rejects_wrong_duration(entry):
    original = _spec(entry)
    extracted = _wrong_duration_extractor(original)
    assert _THEORY.equivalence_check(original, extracted) is False


@pytest.mark.parametrize("entry", _CATALOG, ids=[e["name"] for e in _CATALOG])
def test_gate_rejects_wrong_deadline(entry):
    original = _spec(entry)
    extracted = _wrong_deadline_extractor(original)
    assert _THEORY.equivalence_check(original, extracted) is False
