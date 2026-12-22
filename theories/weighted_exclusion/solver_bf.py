"""
Brute-force subset enumeration cross-check for weighted_exclusion (T1.2b).

Orthogonality properties vs. NetworkX (primary):
  - No NetworkX calls, no graph objects, no max-flow/min-cut algorithm
  - No Z3 or external solver dependencies - pure Python stdlib only
  - Validates bipartiteness via pure-Python BFS 2-coloring
  - Computes minimum weighted vertex cover tau_w(G) by exhaustive 2^n subset
    enumeration in increasing total weight order

Intended use: offline certification cross-check for small instances (n <= BF_CAP=15).
"""

from __future__ import annotations

import math
from collections import deque
from itertools import combinations

from theories.base import SolveResult, SpecContractError
from theories.weighted_exclusion.valid_state import validate_semantics

BF_CAP = 15


def _validate_entities(entities: object) -> set:
    if not isinstance(entities, list):
        raise ValueError(
            f"solve_bf: 'entities' must be a list, got {type(entities).__name__}"
        )
    if len(entities) < 2:
        raise ValueError(
            f"solve_bf: 'entities' must have at least 2 elements, got {len(entities)}"
        )
    try:
        entity_set = set(entities)
    except TypeError as exc:
        raise ValueError(f"all items in 'entities' must be hashable: {exc}") from exc
    if len(entity_set) != len(entities):
        raise ValueError("duplicate entries found in 'entities'")
    return entity_set


def _validate_conflicts(conflicts: object, entity_set: set) -> list[tuple]:
    if not isinstance(conflicts, list):
        raise ValueError(
            f"solve_bf: 'conflicts' must be a list, got {type(conflicts).__name__}"
        )
    seen_conflicts: set[frozenset] = set()
    edges: list[tuple] = []
    for i, edge in enumerate(conflicts):
        if not (isinstance(edge, (list, tuple)) and len(edge) == 2):
            raise ValueError(f"conflict at index {i} must be a 2-tuple: {edge!r}")
        u, v = edge[0], edge[1]
        try:
            u_in = u in entity_set
            v_in = v in entity_set
        except TypeError as exc:
            raise ValueError(f"conflict endpoints must be hashable: {edge!r}") from exc
        if not u_in or not v_in:
            missing = [x for x in (u, v) if x not in entity_set]
            raise ValueError(
                f"conflict ({u!r}, {v!r}) references unknown entity: {missing}"
            )
        if u == v:
            raise ValueError(f"conflict ({u!r}, {v!r}) is a self-loop")
        key = frozenset({u, v})
        if key in seen_conflicts:
            raise ValueError(f"duplicate conflict ({u!r}, {v!r})")
        seen_conflicts.add(key)
        edges.append((u, v))
    return edges


def _bfs_component_bipartite(start: object, adj: dict, color: dict) -> None:
    color[start] = 0
    queue: deque = deque([start])
    while queue:
        curr = queue.popleft()
        next_color = 1 - color[curr]
        for nbr in adj[curr]:
            if nbr not in color:
                color[nbr] = next_color
                queue.append(nbr)
            elif color[nbr] == color[curr]:
                raise SpecContractError(
                    "weighted_exclusion.solve_bf: graph is not bipartite"
                )


def _check_bipartite(entities: list, edges: list[tuple]) -> None:
    adj: dict = {u: [] for u in entities}
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    color: dict = {}
    for start in entities:
        if start not in color:
            _bfs_component_bipartite(start, adj, color)


def _validate_weights(weights: object, entity_set: set) -> None:
    if not isinstance(weights, dict):
        raise ValueError(
            f"solve_bf: 'weights' must be a dict, got {type(weights).__name__}"
        )
    weight_keys = set(weights.keys())
    if weight_keys != entity_set:
        missing = sorted(entity_set - weight_keys, key=str)
        extra = sorted(weight_keys - entity_set, key=str)
        raise ValueError(
            f"'weights' keys must match 'entities' (missing={missing}, extra={extra})"
        )
    for ent, w in weights.items():
        if isinstance(w, bool) or not isinstance(w, (int, float)):
            raise ValueError(
                f"weight for {ent!r} must be numeric (bool excluded), got {w!r}"
            )
        if not math.isfinite(w) or w <= 0:
            raise ValueError(
                f"weight for {ent!r} must be finite and > 0, got {w!r}"
            )


def _validate_budget(budget: object) -> None:
    if isinstance(budget, bool) or not isinstance(budget, (int, float)):
        raise ValueError(f"'budget' must be numeric (bool excluded), got {budget!r}")
    if not math.isfinite(budget) or budget < 0:
        raise ValueError(f"'budget' must be finite and >= 0, got {budget!r}")


def _validate_spec(spec: dict) -> None:
    if not isinstance(spec, dict):
        raise ValueError(f"solve_bf: spec must be a dict, got {type(spec).__name__}")
    for key in ("entities", "conflicts", "weights", "budget"):
        if key not in spec:
            raise KeyError(f"solve_bf: spec missing required key: '{key}'")
    entity_set = _validate_entities(spec["entities"])
    edges = _validate_conflicts(spec["conflicts"], entity_set)
    _check_bipartite(spec["entities"], edges)
    _validate_weights(spec["weights"], entity_set)
    _validate_budget(spec["budget"])
    validate_semantics(spec)


def _find_min_weight_cover(
    entities: list,
    conflicts: list,
    weights: dict,
) -> tuple[tuple, float]:
    if not conflicts:
        return (), 0.0
    n = len(entities)
    all_subsets = [
        combo
        for k in range(n + 1)
        for combo in combinations(entities, k)
    ]
    all_subsets.sort(key=lambda combo: sum(float(weights[e]) for e in combo))
    for combo in all_subsets:
        combo_set = set(combo)
        if all(u in combo_set or v in combo_set for u, v in conflicts):
            cut_weight = float(sum(weights[e] for e in combo))
            return combo, cut_weight
    # Unreachable since full entity set covers all valid conflicts
    full = tuple(entities)
    return full, float(sum(weights[e] for e in full))


def solve_bf(spec: dict) -> SolveResult | None:
    """
    Exhaustive 2^n subset enumeration solver for weighted_exclusion.

    Validates spec before checking BF_CAP (P6.6).
    Returns None when len(entities) > BF_CAP.
    """
    _validate_spec(spec)
    entities = spec["entities"]
    if len(entities) > BF_CAP:
        return None

    best_cover, cut_weight = _find_min_weight_cover(
        entities, spec["conflicts"], spec["weights"]
    )
    sat = cut_weight <= float(spec["budget"])
    sorted_cover = sorted(best_cover, key=str)
    return SolveResult(
        sat=sat,
        model={"cover": sorted_cover} if sat else None,
        formal_record={
            "sat": sat,
            "cut_weight": cut_weight,
            "cover": sorted_cover if sat else None,
        },
    )
