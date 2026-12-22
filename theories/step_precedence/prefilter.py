"""
Prefilter and graph primitives for step_precedence.

Responsibilities:
  - build_dependency_graph: construct nx.DiGraph from spec; used by solver.py
  - prefilter: validate spec integrity, verify acyclicity, and prune candidates
    violating target_N_ord bounds.
"""

import math
from typing import Any

import networkx as nx

from theories.graph_utils import build_dependency_graph  # noqa: F401  re-export
from theories.step_precedence.constants import N_ORD_CAP_STR
from theories.step_precedence.valid_state import validate_semantics


def _in_range(value: int | str, target: int | str | list[int] | tuple[int, int]) -> bool:
    if isinstance(value, str):
        return value == target
    if isinstance(target, (list, tuple)):
        lo, hi = target
        return lo <= value <= hi
    return value == target


def _validate_edges(deps: list[Any], entity_set: set[Any]) -> bool:
    """Return True iff every dependency is a valid 2-element non-self-loop edge in entity_set."""
    for edge in deps:
        if not isinstance(edge, (list, tuple)) or len(edge) != 2:
            return False
        u, v = edge
        try:
            u_in = u in entity_set
            v_in = v in entity_set
        except TypeError as err:
            raise ValueError(f"dependency endpoints must be hashable: {edge!r}") from err
        if not u_in or not v_in or u == v:
            return False
    return True


def _check_target_bounds(
    spec: dict[str, Any], G: nx.DiGraph, entity_count: int
) -> bool:
    """Check optional target_n and target_N_ord synthesis bounds against DAG G."""
    if "target_n" in spec:
        raw_target_n = spec["target_n"]
        if isinstance(raw_target_n, bool) or not isinstance(raw_target_n, int):
            raise ValueError(f"target_n must be an integer, got {raw_target_n!r}")
        if raw_target_n != entity_count:
            return False
        target_n = raw_target_n
    else:
        target_n = entity_count

    target_n_ord = spec.get("target_N_ord")
    if target_n_ord is None or target_n_ord == N_ORD_CAP_STR:
        return True

    if isinstance(target_n_ord, bool):
        raise ValueError(f"target_N_ord must not be bool, got {target_n_ord!r}")
    if isinstance(target_n_ord, (list, tuple)):
        if len(target_n_ord) != 2 or any(
            isinstance(bound, bool) or not isinstance(bound, int)
            for bound in target_n_ord
        ):
            raise ValueError(
                f"target_N_ord range must be a 2-element list of ints, got {target_n_ord!r}"
            )
        hi = target_n_ord[1]
    elif isinstance(target_n_ord, int):
        hi = target_n_ord
    else:
        raise ValueError(f"target_N_ord must be int, range, or {N_ORD_CAP_STR!r}, got {target_n_ord!r}")

    longest = nx.dag_longest_path_length(G) + 1  # length in vertices
    if longest == target_n:
        if not _in_range(1, target_n_ord):
            return False
    elif hi < 2:
        # No Hamiltonian path implies N_ord >= 2
        return False

    isolated = sum(1 for _, deg in G.degree() if deg == 0)
    if isolated > 1 and math.factorial(isolated) > hi:
        return False
    return True


def prefilter(spec: dict[str, Any]) -> bool:
    """
    Returns True iff spec is structurally valid, acyclic, and compatible
    with target_N_ord (if specified).

    Called by the generator/pipeline on proposed SAT candidates only.
    Must NOT be called on the UNSAT twin (cyclic by construction).
    """
    if not isinstance(spec, dict):
        raise ValueError(f"prefilter: spec must be a dict, got {type(spec).__name__}")
    for key in ("entities", "dependencies"):
        if key not in spec:
            raise KeyError(f"prefilter: required key '{key}' missing from spec")
    validate_semantics(spec)

    entities = spec["entities"]
    deps = spec["dependencies"]
    if not isinstance(entities, (list, tuple)):
        raise ValueError(f"prefilter: 'entities' must be a list, got {type(entities).__name__}")
    if not isinstance(deps, (list, tuple)):
        raise ValueError(f"prefilter: 'dependencies' must be a list, got {type(deps).__name__}")

    # Duplicate entities would silently collapse in the graph
    try:
        entity_set = set(entities)
    except TypeError as err:
        raise ValueError(f"all entities must be hashable identifiers: {err}") from err
    if len(entity_set) != len(entities):
        return False

    if not _validate_edges(list(deps), entity_set):
        return False

    G = build_dependency_graph(spec)
    if not nx.is_directed_acyclic_graph(G):
        return False

    return _check_target_bounds(spec, G, len(entities))
