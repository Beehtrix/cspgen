"""
Prefilter for parallel_workflow_cover (T2.2b).

Validates spec structural integrity (entities, dependencies, workers >= 1)
and checks acyclicity. No polynomial T2.2b-specific filter: any acyclic DAG
with workers >= 1 passes.
"""

import networkx as nx

from theories.graph_utils import build_dependency_graph


def prefilter(spec: dict) -> bool:
    """
    Returns True iff spec is structurally valid: non-empty entities,
    workers >= 1, no ghost nodes or self-loops, and the dependency graph is a DAG.
    """
    if not isinstance(spec, dict):
        return False

    entities = spec.get("entities", [])
    workers = spec.get("workers", 0)

    if not isinstance(entities, (list, tuple)) or not entities:
        return False

    try:
        entity_set = set(entities)
    except TypeError:
        return False
    if len(entity_set) != len(entities):
        return False

    if isinstance(workers, bool) or not isinstance(workers, int) or workers < 1:
        return False

    deps = spec.get("dependencies", [])
    if not isinstance(deps, (list, tuple)):
        return False
    for edge in deps:
        if not isinstance(edge, (list, tuple)) or len(edge) != 2:
            return False
        u, v = edge
        try:
            if u not in entity_set or v not in entity_set:
                return False
        except TypeError:
            return False
        if u == v:
            return False

    G = build_dependency_graph({"entities": entities, "dependencies": deps})
    return nx.is_directed_acyclic_graph(G)
