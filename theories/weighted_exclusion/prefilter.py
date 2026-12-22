import math
from typing import TypeGuard

import networkx as nx


def _is_finite_number(val: object) -> TypeGuard[int | float]:
    return not isinstance(val, bool) and isinstance(val, (int, float)) and math.isfinite(val)


def _validate_prefilter_entities(entities: object) -> set | None:
    if not isinstance(entities, list) or len(entities) < 2:
        return None
    try:
        entity_set = set(entities)
    except TypeError:
        return None
    if len(entity_set) != len(entities):
        return None
    return entity_set


def _validate_prefilter_conflicts(conflicts: object, entity_set: set) -> bool:
    if not isinstance(conflicts, list):
        return False
    seen: set[frozenset] = set()
    for edge in conflicts:
        if not (isinstance(edge, (list, tuple)) and len(edge) == 2):
            return False
        u, v = edge[0], edge[1]
        try:
            endpoints_ok = (u in entity_set) and (v in entity_set)
        except TypeError:
            return False
        if not endpoints_ok or u == v:
            return False
        key = frozenset({u, v})
        if key in seen:
            return False
        seen.add(key)
    return True


def _validate_prefilter_weights_and_budget(
    weights: object,
    budget: object,
    entity_set: set,
) -> bool:
    if not isinstance(weights, dict):
        return False
    if set(weights.keys()) != entity_set:
        return False
    for w in weights.values():
        if not _is_finite_number(w) or float(w) <= 0:
            return False
    return _is_finite_number(budget) and float(budget) >= 0


def _compute_cut_weight(G: nx.Graph, weights: dict) -> float:
    """
    Builds the flow network N for the weighted bipartite vertex cover problem and
    returns the minimum s-t cut value, which equals tau_w(G) by Max-Flow Min-Cut.

    Uses Python object() sentinels for s and t - entity names are unconstrained
    and may be strings like "s" or "t".
    """
    if G.number_of_edges() == 0:
        return 0.0

    color = nx.bipartite.color(G)
    v_left = {n for n, c in color.items() if c == 0}
    v_right = set(G.nodes()) - v_left

    s = object()
    t = object()
    N = nx.DiGraph()

    for u in v_left:
        N.add_edge(s, u, capacity=float(weights[u]))
    for v in v_right:
        N.add_edge(v, t, capacity=float(weights[v]))
    for u, v in G.edges():
        if u in v_left and v in v_right:
            N.add_edge(u, v, capacity=float("inf"))
        else:
            N.add_edge(v, u, capacity=float("inf"))

    cut_value, _ = nx.minimum_cut(N, s, t)
    return cut_value


def prefilter(spec: dict) -> bool:
    if not isinstance(spec, dict):
        return False
    for key in ("entities", "conflicts", "weights", "budget"):
        if key not in spec:
            raise KeyError(f"prefilter: required key '{key}' missing from spec")

    entity_set = _validate_prefilter_entities(spec["entities"])
    if entity_set is None:
        return False
    if not _validate_prefilter_conflicts(spec["conflicts"], entity_set):
        return False
    if not _validate_prefilter_weights_and_budget(
        spec["weights"], spec["budget"], entity_set
    ):
        return False

    G = nx.Graph()
    G.add_nodes_from(spec["entities"])
    G.add_edges_from(spec["conflicts"])
    try:
        nx.bipartite.color(G)
    except nx.NetworkXError:
        return False

    if "target_cut_weight" in spec:
        target_cw = spec["target_cut_weight"]
        if not _is_finite_number(target_cw):
            return False
        cut_weight = _compute_cut_weight(G, spec["weights"])
        if not math.isclose(cut_weight, float(target_cw), rel_tol=1e-9, abs_tol=1e-9):
            return False
    return True
