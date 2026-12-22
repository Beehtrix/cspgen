"""
Unit tests for theories/step_precedence/solver_graphlib.py.

Known-answer pins verify the pure-Python graphlib solver independently of
NetworkX. Catalog agreement test cross-checks against the canonical catalog
produced by the primary solver.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from theories.step_precedence.solver_graphlib import solve_graphlib

ROOT = Path(__file__).parent.parent.parent.parent
_CATALOG = ROOT / "catalogs" / "step_precedence" / "canonical.json"


# --- SAT path ----------------------------------------------------------------

def test_linear_chain_sat():
    spec = {
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "B"], ["B", "C"]],
    }
    result = solve_graphlib(spec)
    assert result.sat is True
    assert result.model is not None
    assert result.formal_record["N_ord"] == 1
    assert result.formal_record["longest_path_hops"] == 2
    assert result.formal_record["sat_certificate"] == "SAT"
    assert result.formal_record["unsat_certificate"] is None
    assert result.model["Order"] == ["A", "B", "C"]


def test_antichain_sat():
    spec = {"entities": ["A", "B", "C"], "dependencies": []}
    result = solve_graphlib(spec)
    assert result.sat is True
    assert result.formal_record["N_ord"] == 6
    assert result.formal_record["longest_path_hops"] == 0
    assert result.model is not None
    assert set(result.model["Order"]) == {"A", "B", "C"}


def test_diamond_sat():
    spec = {
        "entities": ["A", "B", "C", "D"],
        "dependencies": [["A", "B"], ["A", "C"], ["B", "D"], ["C", "D"]],
    }
    result = solve_graphlib(spec)
    assert result.sat is True
    assert result.formal_record["N_ord"] == 2
    assert result.formal_record["longest_path_hops"] == 2
    assert result.model is not None
    ordering = result.model["Order"]
    pos = {e: i for i, e in enumerate(ordering)}
    for u, v in spec["dependencies"]:  # type: ignore[attr-defined]
        assert pos[u] < pos[v]


def test_single_entity_sat():
    spec = {"entities": ["A"], "dependencies": []}
    result = solve_graphlib(spec)
    assert result.sat is True
    assert result.formal_record["N_ord"] == 1
    assert result.formal_record["longest_path_hops"] == 0
    assert result.model is not None
    assert result.model["Order"] == ["A"]


def test_two_node_chain_sat():
    spec = {"entities": ["X", "Y"], "dependencies": [["X", "Y"]]}
    result = solve_graphlib(spec)
    assert result.sat is True
    assert result.formal_record["N_ord"] == 1
    assert result.formal_record["longest_path_hops"] == 1
    assert result.model is not None
    assert result.model["Order"] == ["X", "Y"]


def test_ordering_respects_deps():
    spec: dict[str, Any] = {
        "entities": ["A", "B", "C", "D"],
        "dependencies": [["A", "B"], ["B", "C"], ["C", "D"]],
    }
    result = solve_graphlib(spec)
    assert result.sat is True
    assert result.model is not None
    ordering = result.model["Order"]
    pos = {e: i for i, e in enumerate(ordering)}
    for a, b in spec["dependencies"]:
        assert pos[a] < pos[b]


# --- UNSAT path --------------------------------------------------------------

def test_cycle_unsat():
    spec = {
        "entities": ["A", "B"],
        "dependencies": [["A", "B"], ["B", "A"]],
    }
    result = solve_graphlib(spec)
    assert result.sat is False
    assert result.model is None
    assert result.formal_record["is_dag"] is False
    assert result.formal_record["N_ord"] is None
    assert result.formal_record["Order"] is None
    cert = result.formal_record["unsat_certificate"]
    assert cert["type"] == "cycle"
    assert cert["detected"] is True


def test_c3_cycle_unsat():
    spec = {
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "B"], ["B", "C"], ["C", "A"]],
    }
    result = solve_graphlib(spec)
    assert result.sat is False
    assert result.model is None
    assert result.formal_record["is_dag"] is False
    assert result.formal_record["N_ord"] is None
    assert result.formal_record["Order"] is None
    assert result.formal_record["unsat_certificate"]["type"] == "cycle"


def test_self_loop_unsat():
    spec = {"entities": ["A"], "dependencies": [["A", "A"]]}
    result = solve_graphlib(spec)
    assert result.sat is False
    assert result.model is None
    assert result.formal_record["unsat_certificate"]["type"] == "cycle"


def test_isolated_cycle_component_unsat():
    # A->B (valid chain) + C->D->C (isolated cycle)
    spec = {
        "entities": ["A", "B", "C", "D"],
        "dependencies": [["A", "B"], ["C", "D"], ["D", "C"]],
    }
    result = solve_graphlib(spec)
    assert result.sat is False
    assert result.model is None
    assert result.formal_record["is_dag"] is False
    assert result.formal_record["unsat_certificate"]["type"] == "cycle"


# --- N_ord cap ---------------------------------------------------------------

def test_n_ord_cap():
    # 15 isolated nodes: 15! >> 10,000 - should return ">10000"
    entities = [str(i) for i in range(15)]
    spec = {"entities": entities, "dependencies": []}
    result = solve_graphlib(spec)
    assert result.sat is True
    assert result.formal_record["N_ord"] == ">10000"


# --- Boundary validation -----------------------------------------------------

def test_missing_required_key_raises():
    with pytest.raises(KeyError, match="entities"):
        solve_graphlib({"dependencies": []})


def test_missing_dependencies_key_raises():
    with pytest.raises(KeyError, match="dependencies"):
        solve_graphlib({"entities": ["A", "B"]})


def test_non_list_entities_raises():
    with pytest.raises(TypeError, match="entities"):
        solve_graphlib({"entities": "A B C", "dependencies": []})


def test_non_list_dependencies_raises():
    with pytest.raises(TypeError, match="dependencies"):
        solve_graphlib({"entities": ["A", "B"], "dependencies": "A->B"})


def test_duplicate_entity_raises():
    with pytest.raises(ValueError, match="unique"):
        solve_graphlib({"entities": ["A", "A", "B"], "dependencies": []})


def test_malformed_dependency_raises():
    with pytest.raises(ValueError, match="2-element list"):
        solve_graphlib({"entities": ["A", "B", "C"], "dependencies": [["A"]]})


def test_malformed_dependency_over_arity_raises():
    with pytest.raises(ValueError, match="2-element list"):
        solve_graphlib({"entities": ["A", "B", "C"], "dependencies": [["A", "B", "C"]]})


def test_ghost_entity_in_dependency_raises():
    with pytest.raises(ValueError, match="not in entities"):
        solve_graphlib({"entities": ["A", "B"], "dependencies": [["A", "X"]]})


def test_entities_unhashable_element_raises():
    with pytest.raises(ValueError, match="unhashable"):
        solve_graphlib({"entities": [["A", "B"], "C"], "dependencies": []})


def test_dependency_unhashable_endpoint_raises():
    with pytest.raises(ValueError, match="unhashable"):
        solve_graphlib({"entities": ["A", "B"], "dependencies": [[{}, "B"]]})


def test_empty_entities_raises():
    with pytest.raises(ValueError, match="non-empty"):
        solve_graphlib({"entities": [], "dependencies": []})


@pytest.mark.parametrize(
    "bad_sem",
    [
        {"dependency_direction": "dependent_before_prerequisite"},
        {"strict_total_order": False},
        {"strict_total_order": 1},
        {"unknown": True},
        "canonical",
    ],
)
def test_contradictory_semantics_raises(bad_sem):
    with pytest.raises(ValueError, match="semantics"):
        solve_graphlib({"entities": ["A", "B"], "dependencies": [["A", "B"]], "semantics": bad_sem})


# --- Catalog agreement -------------------------------------------------------

_catalog_entries = json.loads(_CATALOG.read_text(encoding="utf-8")) if _CATALOG.exists() else []


def test_catalog_is_non_empty():
    if not _CATALOG.exists():
        pytest.skip("canonical.json not yet built")
    assert len(_catalog_entries) > 0, "canonical.json catalog must not be empty"


@pytest.mark.skipif(not _CATALOG.exists(), reason="canonical.json not yet built")
@pytest.mark.parametrize(
    "entry", _catalog_entries, ids=[e["name"] for e in _catalog_entries]
)
def test_catalog_agreement(entry):
    spec = {
        "entities": entry["entities"],
        "dependencies": entry["dependencies"],
    }
    result = solve_graphlib(spec)
    assert result.sat is True, f"graphlib returned UNSAT for catalog entry {entry['name']!r}"
    assert result.formal_record["N_ord"] == entry["N_ord"], (
        f"N_ord mismatch for {entry['name']!r}: "
        f"graphlib={result.formal_record['N_ord']} catalog={entry['N_ord']}"
    )
    assert result.formal_record["longest_path_hops"] == entry["longest_path_hops"], (
        f"longest_path_hops mismatch for {entry['name']!r}: "
        f"graphlib={result.formal_record['longest_path_hops']} "
        f"catalog={entry['longest_path_hops']}"
    )
    assert result.model is not None
    ordering = result.model["Order"]
    pos = {e: i for i, e in enumerate(ordering)}
    for u, v in entry["dependencies"]:
        assert pos[u] < pos[v], (
            f"{entry['name']!r}: ordering {ordering!r} violates {u!r} before {v!r}"
        )


@pytest.mark.skipif(not _CATALOG.exists(), reason="canonical.json not yet built")
@pytest.mark.parametrize(
    "entry", _catalog_entries, ids=[e["name"] for e in _catalog_entries]
)
def test_catalog_unsat_twin_agreement(entry):
    result = solve_graphlib(entry["unsat_twin"])
    assert result.sat is False, f"graphlib returned SAT for unsat_twin of {entry['name']!r}"
    assert result.formal_record["unsat_certificate"]["type"] == "cycle"
