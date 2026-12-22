"""
Independent cross-check solver for parallel_workflow_cover (T2.2b).

Computes maximum antichain size alpha(G) by exhaustive enumeration over all
subsets of V, largest first. Returns the first (largest) antichain found.

Time complexity: O(2^n * n^2). Guarded by BF_CAP = 20.
Intended use: offline consensus check against the NetworkX Dilworth primary solver.
"""

import itertools

import networkx as nx

from theories.graph_utils import build_dependency_graph

BF_CAP = 20


def _validate_spec(spec: dict) -> list:
    if not isinstance(spec, dict):
        raise TypeError(f"spec must be a dict, got {type(spec).__name__}")
    if "entities" not in spec:
        raise KeyError("spec missing required key 'entities'")
    entities = spec["entities"]
    if not isinstance(entities, list):
        raise TypeError(f"entities must be a list, got {type(entities).__name__}")
    try:
        entity_set = set(entities)
    except TypeError as exc:
        raise ValueError("entities must be hashable") from exc
    if len(entity_set) != len(entities):
        raise ValueError("entities contains duplicates")
    dependencies = spec.get("dependencies", [])
    if not isinstance(dependencies, list):
        raise TypeError(f"dependencies must be a list, got {type(dependencies).__name__}")
    for dep in dependencies:
        if not isinstance(dep, (list, tuple)) or len(dep) != 2:
            raise ValueError(f"each dependency must be a 2-element list or tuple, got {dep!r}")
        u, v = dep
        try:
            if u not in entity_set or v not in entity_set:
                raise ValueError(
                    f"dependency endpoint {u!r} or {v!r} is not in entity set"
                )
        except TypeError as exc:
            raise ValueError(
                f"dependency endpoint in {dep!r} must be hashable"
            ) from exc
    return entities


def _is_antichain(subset, G_star: nx.DiGraph) -> bool:
    return all(
        not G_star.has_edge(u, v) and not G_star.has_edge(v, u)
        for u, v in itertools.combinations(subset, 2)
    )


def solve_bf(spec: dict) -> tuple[int, list] | None:
    entities = _validate_spec(spec)
    n = len(entities)

    if n > BF_CAP:
        return None

    if n == 0:
        return (0, [])

    G = build_dependency_graph({"entities": entities, "dependencies": spec.get("dependencies", [])})
    if not nx.is_directed_acyclic_graph(G):
        raise ValueError("dependency graph must be a directed acyclic graph (DAG)")

    G_star = nx.transitive_closure(G)

    assert set(G.nodes()) == set(entities), "graph vertices must match declared entities"
    V = list(entities)

    for size in range(n, 0, -1):
        for subset in itertools.combinations(V, size):
            if _is_antichain(subset, G_star):
                return (size, list(subset))

    raise RuntimeError("unreachable: non-empty DAG must contain an antichain of size >= 1")
