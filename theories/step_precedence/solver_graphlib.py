"""
Independent solver for step_precedence using Python stdlib graphlib only.

Used exclusively as a cross-check against the primary NetworkX solver in
build_annotated_catalog.py. Not intended for production puzzle generation.

Zero external dependencies - graphlib ships with Python 3.9+.

Computes:
  SAT/UNSAT           graphlib.TopologicalSorter (CycleError -> UNSAT)
  N_ord               bitmask DP, capped at 10,000
  longest_path_hops topological DP, O(V+E)

Note: graphlib.CycleError yields cycle nodes, not a directed edge list.
The UNSAT cross-check confirms cycle existence only; it does not reproduce
the edge-list certificate stored in the primary solver's unsat_certificate.
"""

import graphlib
from typing import Any

from theories.base import SolveResult
from theories.step_precedence.constants import N_ORD_CAP
from theories.step_precedence.valid_state import validate_semantics

_N_ORD_CAP = N_ORD_CAP  # alias - keeps _count_orderings_dp default in sync with constants.py


def _count_orderings_recurse(
    mask: int,
    n: int,
    prereq: list[int],
    cap: int,
    memo: dict[int, int],
) -> int:
    """Recursive bitmask DP helper counting valid topological completions."""
    if mask == 0:
        return 1
    if mask in memo:
        return memo[mask]

    total = 0
    for i in range(n):
        if not ((mask >> i) & 1 and (prereq[i] & mask) == 0):
            continue
        total += _count_orderings_recurse(mask ^ (1 << i), n, prereq, cap, memo)
        if total > cap:
            memo[mask] = cap + 1
            return cap + 1

    memo[mask] = total
    return total


def _count_orderings_dp(
    entities: list[str],
    dependencies: list[list[str]],
    cap: int = _N_ORD_CAP,
) -> int | str:
    name_to_id = {name: i for i, name in enumerate(entities)}
    n = len(entities)
    prereq = [0] * n
    for a, b in dependencies:
        prereq[name_to_id[b]] |= 1 << name_to_id[a]

    memo: dict[int, int] = {}
    result = _count_orderings_recurse((1 << n) - 1, n, prereq, cap, memo)
    return f">{cap}" if result > cap else result


def _critical_path_dp(
    entities: list[str],
    succs: dict[str, list[str]],
    topo_order: list[str],
) -> int:
    dist = {e: 0 for e in entities}
    for u in topo_order:
        for v in succs.get(u, []):
            dist[v] = max(dist[v], dist[u] + 1)
    return max(dist.values(), default=0)


def _validate_graphlib_spec(
    spec: dict[str, Any],
) -> tuple[list[Any], list[Any], dict[Any, set[Any]], dict[Any, list[Any]]]:
    """Boundary validation for solve_graphlib (R7 / P6.6)."""
    if not isinstance(spec, dict):
        raise ValueError(f"spec must be a dict, got {type(spec).__name__}")
    required_keys = {"entities", "dependencies"}
    missing = required_keys - spec.keys()
    if missing:
        raise KeyError(f"spec missing required keys: {sorted(missing, key=str)}")
    validate_semantics(spec)

    entities = spec["entities"]
    dependencies = spec["dependencies"]

    if not isinstance(entities, list):
        raise TypeError(f"spec 'entities' must be a list; got {type(entities).__name__}")
    if not isinstance(dependencies, list):
        raise TypeError(f"spec 'dependencies' must be a list; got {type(dependencies).__name__}")
    if not entities:
        raise ValueError("spec 'entities' must be non-empty")

    try:
        entity_set = set(entities)
    except TypeError as err:
        raise ValueError(f"spec 'entities' contains unhashable element: {err}") from err
    if len(entities) != len(entity_set):
        duplicates = {x for x in entities if entities.count(x) > 1}
        raise ValueError(
            f"spec 'entities' must be unique; duplicates: {sorted(duplicates, key=str)}"
        )

    preds: dict[Any, set[Any]] = {e: set() for e in entities}
    succs: dict[Any, list[Any]] = {e: [] for e in entities}
    for dep in dependencies:
        if not isinstance(dep, (list, tuple)) or len(dep) != 2:
            raise ValueError(
                f"each dependency must be a 2-element list [before, after]; got {dep!r}"
            )
        a, b = dep
        try:
            a_in = a in entity_set
            b_in = b in entity_set
        except TypeError as err:
            raise ValueError(f"unhashable endpoint in dependency {dep!r}: {err}") from err
        if not (a_in and b_in):
            missing_entities = [x for x in (a, b) if x not in entity_set]
            raise ValueError(
                f"dependency [{a!r}, {b!r}] references {missing_entities!r} which is not in entities"
            )
        preds[b].add(a)
        succs[a].append(b)

    return entities, dependencies, preds, succs


def solve_graphlib(spec: dict[str, Any]) -> SolveResult:
    # 1. Structural and relational boundary validation
    entities, dependencies, preds, succs = _validate_graphlib_spec(spec)

    # 2. Solver execution
    try:
        ordering = list(graphlib.TopologicalSorter(preds).static_order())
    except graphlib.CycleError as exc:
        nodes = list(exc.args[1]) if len(exc.args) > 1 else []
        return SolveResult(
            sat=False,
            model=None,
            formal_record={
                "is_dag": False,
                "N_ord": None,
                "Order": None,
                "longest_path_hops": None,
                "sat_certificate": None,
                "unsat_certificate": {"type": "cycle", "detected": True, "nodes": nodes},
            },
        )

    N_ord = _count_orderings_dp(entities, dependencies)
    longest_path_hops = _critical_path_dp(entities, succs, ordering)

    return SolveResult(
        sat=True,
        model={"Order": ordering},
        formal_record={
            "is_dag": True,
            "N_ord": N_ord,
            "Order": ordering,
            "longest_path_hops": longest_path_hops,
            "sat_certificate": "SAT",
            "unsat_certificate": None,
        },
    )
