"""
Prose wrapper equivalence gate tests.

Validates that equivalence_check reliably gates simulated LLM extraction
outputs before the prose wrapper is built.

Uses canonical catalog entries as originals. Hand-crafted extractors simulate
what an LLM might produce after reading a prose puzzle description - both
valid (semantically equivalent) and erroneous (partial-order-changing) outputs.

Gate rule: accept iff both specs encode the same partial order under the same
entity names. Naming drift (renamed entities) is an explicit out-of-scope
assumption for step_precedence; names are semantically meaningful here.
"""

import copy
import json
from pathlib import Path

import networkx as nx
import pytest

from theories.step_precedence.solver import StepPrecedenceTheory

_THEORY = StepPrecedenceTheory()

_CATALOG = json.loads(
    (Path(__file__).parent / "../../../catalogs/step_precedence/canonical.json")
    .resolve()
    .read_text()
)


def _spec(entry: dict) -> dict:
    return {"entities": entry["entities"], "dependencies": entry["dependencies"]}


# -- hand-crafted extractors ---------------------------------------------------


def _transitive_closure_extractor(spec: dict) -> dict:
    """Adds all implied edges (transitive closure). LLMs often state 'A before C'
    even when A->B->C already implies it - this simulates that over-specification."""
    G = nx.DiGraph()
    G.add_nodes_from(spec["entities"])
    G.add_edges_from(spec["dependencies"])
    TC = nx.transitive_closure(G)
    return {
        "entities": list(spec["entities"]),
        "dependencies": [[u, v] for u, v in TC.edges()],
    }


def _reordered_deps_extractor(spec: dict) -> dict:
    """Reverses the dependency list. LLMs do not guarantee consistent list order
    when enumerating constraints; order must not affect equivalence."""
    return {
        "entities": list(spec["entities"]),
        "dependencies": list(reversed(spec["dependencies"])),
    }


def _dropped_entity_extractor(spec: dict) -> dict:
    """Drops the last entity and all edges referencing it. Simulates an LLM
    that omits one step entirely when reconstructing the spec from prose."""
    dropped = spec["entities"][-1]
    return {
        "entities": spec["entities"][:-1],
        "dependencies": [
            [a, b] for a, b in spec["dependencies"]
            if a != dropped and b != dropped
        ],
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
    # Flipping one edge in a DAG cannot create a cycle (no return path exists),
    # so transitive_reduction runs cleanly - the gate rejects on edge-set mismatch.
    assert _THEORY.equivalence_check(original, extracted) is False
