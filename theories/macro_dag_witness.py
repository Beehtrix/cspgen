"""Exact optimal-subset witness counters for MacroDAG ENTITY_SET suppliers."""
from __future__ import annotations

from collections import deque
from typing import Any

import networkx as nx

from theories.dimensions import Dimension
from theories.graph_utils import build_dependency_graph
from theories.macro_dag import _edge_to_dim, _port_from_slug, _unit_id_from_slug


def _propagate_vc_assignment(
    node: str,
    val: bool,
    state: dict[str, bool],
    graph: nx.Graph,
    partner: dict[str, str],
) -> bool:
    """Propagate vertex-cover membership constraints along matching and graph edges."""
    queue: deque[tuple[str, bool]] = deque([(node, val)])
    while queue:
        cur, cur_val = queue.popleft()
        if cur in state:
            if state[cur] != cur_val:
                return False
            continue
        state[cur] = cur_val
        if cur in partner:
            queue.append((partner[cur], not cur_val))
        if not cur_val:
            for neighbor in graph.neighbors(cur):
                queue.append((str(neighbor), True))
    return True


def count_min_vertex_covers(spec: dict[str, Any]) -> int:
    """Count all minimum vertex covers of size tau(G) for a bipartite_vertex_cover spec."""
    graph: nx.Graph = nx.Graph()
    graph.add_nodes_from(str(v) for v in spec["vertices"])
    graph.add_edges_from((str(u), str(v)) for u, v in spec["edges"])
    if not nx.is_bipartite(graph):
        raise ValueError("bipartite_vertex_cover graph is not bipartite")
    if graph.number_of_edges() == 0:
        return 1

    color = nx.bipartite.color(graph)
    left_nodes = {n for n, c in color.items() if c == 0}
    matching = nx.bipartite.maximum_matching(graph, top_nodes=left_nodes)
    pairs = [
        (str(u), str(matching[u]))
        for u in sorted(left_nodes, key=str)
        if u in matching
    ]
    partner: dict[str, str] = {}
    for u, v in pairs:
        partner[u] = v
        partner[v] = u

    init_state: dict[str, bool] = {}
    unmatched = {str(n) for n in graph.nodes()} - set(partner.keys())
    for node in sorted(unmatched):
        if not _propagate_vc_assignment(node, False, init_state, graph, partner):
            return 0

    def _dfs(idx: int, state: dict[str, bool]) -> int:
        while idx < len(pairs) and pairs[idx][0] in state:
            idx += 1
        if idx == len(pairs):
            return 1
        u, v = pairs[idx]
        total = 0
        s1 = dict(state)
        if _propagate_vc_assignment(u, True, s1, graph, partner):
            total += _dfs(idx + 1, s1)
        s2 = dict(state)
        if _propagate_vc_assignment(v, True, s2, graph, partner):
            total += _dfs(idx + 1, s2)
        return total

    return _dfs(0, init_state)


def count_max_antichains(spec: dict[str, Any]) -> int:
    """Count all maximum-cardinality antichains for a parallel_workflow_cover spec."""
    graph = build_dependency_graph(spec)
    if graph.number_of_nodes() == 0 or not nx.is_directed_acyclic_graph(graph):
        return 0
    g_star = nx.transitive_closure(graph)
    nodes = list(graph.nodes())
    incomp: nx.Graph = nx.Graph()
    incomp.add_nodes_from(nodes)
    for i, u in enumerate(nodes):
        for v in nodes[i + 1 :]:
            if not g_star.has_edge(u, v) and not g_star.has_edge(v, u):
                incomp.add_edge(u, v)
    cliques = list(nx.find_cliques(incomp))
    if not cliques:
        return 0
    alpha = max(len(c) for c in cliques)
    return sum(1 for c in cliques if len(c) == alpha)


def count_critical_paths(spec: dict[str, Any]) -> int:
    """Count all maximum-duration source-to-sink paths for a critical_path_scheduling spec."""
    graph = build_dependency_graph(spec)
    if graph.number_of_nodes() == 0 or not nx.is_directed_acyclic_graph(graph):
        return 0
    durations: dict[str, int] = spec["durations"]
    dp_len: dict[str, int] = {}
    dp_cnt: dict[str, int] = {}
    for node in nx.topological_sort(graph):
        preds = list(graph.predecessors(node))
        if not preds:
            dp_len[node] = int(durations[node])
            dp_cnt[node] = 1
        else:
            best = max(dp_len[p] for p in preds)
            dp_len[node] = best + int(durations[node])
            dp_cnt[node] = sum(dp_cnt[p] for p in preds if dp_len[p] == best)
    max_len = max(dp_len.values())
    return sum(dp_cnt[n] for n in graph.nodes() if dp_len[n] == max_len)


def count_optimal_entity_set_witnesses(
    theory: str,
    port_name: str,
    unit_spec: dict[str, Any],
) -> int:
    """Count optimal ENTITY_SET witnesses emitted by (theory, port_name)."""
    if theory == "bipartite_vertex_cover" and port_name == "Vertex_cover":
        return count_min_vertex_covers(unit_spec)
    if theory == "parallel_workflow_cover" and port_name == "Antichain_members":
        return count_max_antichains(unit_spec)
    if theory == "critical_path_scheduling" and port_name == "Critical_path":
        return count_critical_paths(unit_spec)
    if (theory, port_name) in {
        ("step_precedence", "Order"),
        ("critical_path_scheduling", "Order"),
        ("parallel_workflow_cover", "Order"),
    }:
        entities = unit_spec.get("entities")
        if not entities:
            return 0
        graph = build_dependency_graph(unit_spec)
        return 1 if nx.is_directed_acyclic_graph(graph) else 0
    raise NotImplementedError(
        f"No ENTITY_SET uniqueness counter for theory={theory!r}, port={port_name!r}"
    )


def audit_macro_dag_entity_set_uniqueness(
    edges: list[dict[str, Any]],
    unit_specs: dict[str, dict[str, Any]],
) -> list[tuple[str, str, str, int]]:
    """Return [(src_uid, src_port, theory, optimal_count), ...] for all ENTITY_SET edges."""
    suppliers: set[tuple[str, str]] = set()
    for edge in edges:
        if _edge_to_dim(edge) != Dimension.ENTITY_SET:
            continue
        src_uid = _unit_id_from_slug(edge["from"])
        src_port = _port_from_slug(edge["from"])
        if src_port is not None:
            suppliers.add((src_uid, src_port))

    results: list[tuple[str, str, str, int]] = []
    for src_uid, src_port in sorted(suppliers):
        spec = unit_specs[src_uid]
        theory = str(spec["theory"])
        count = count_optimal_entity_set_witnesses(theory, src_port, spec)
        results.append((src_uid, src_port, theory, count))
    return results


def assert_unique_entity_set_witnesses(
    edges: list[dict[str, Any]],
    unit_specs: dict[str, dict[str, Any]],
    *,
    context: str = "",
) -> list[tuple[str, str, str, int]]:
    """Raise RuntimeError if any ENTITY_SET supplier has optimal witness count != 1."""
    audit = audit_macro_dag_entity_set_uniqueness(edges, unit_specs)
    offenders = [
        f"{src_uid}.{src_port} ({theory}): count={count}"
        for src_uid, src_port, theory, count in audit
        if count != 1
    ]
    if offenders:
        prefix = f"{context}: " if context else ""
        raise RuntimeError(
            f"{prefix}non-unique ENTITY_SET optimal witnesses detected: "
            + "; ".join(offenders)
        )
    return audit
