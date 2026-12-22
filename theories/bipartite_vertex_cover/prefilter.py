import networkx as nx


def compute_tau(G: nx.Graph) -> int:
    if G.number_of_edges() == 0:
        return 0
    if not nx.is_bipartite(G):
        raise ValueError("Graph is not bipartite; tau is undefined.")
    color = nx.bipartite.color(G)
    top_nodes = {n for n, c in color.items() if c == 0}
    matching = nx.bipartite.maximum_matching(G, top_nodes=top_nodes)
    return len(matching) // 2


def compute_tau_with_matching(G: nx.Graph) -> tuple[int, list]:
    if G.number_of_edges() == 0:
        return 0, []
    if not nx.is_bipartite(G):
        raise ValueError("Graph is not bipartite; tau is undefined.")
    color = nx.bipartite.color(G)
    top_nodes = {n for n, c in color.items() if c == 0}
    matching = nx.bipartite.maximum_matching(G, top_nodes=top_nodes)
    pairs = [[u, v] for u, v in matching.items() if u in top_nodes]
    return len(pairs), pairs


def _validate_prefilter_vertices(vertices: object) -> set | None:
    if not isinstance(vertices, list) or len(vertices) < 2:
        return None
    try:
        vertex_set = set(vertices)
    except TypeError:
        return None
    if len(vertex_set) != len(vertices):
        return None
    return vertex_set


def _validate_prefilter_edges(edges: object, vertex_set: set) -> bool:
    if not isinstance(edges, list):
        return False
    seen_edges: set[frozenset] = set()
    for edge in edges:
        if not (isinstance(edge, (list, tuple)) and len(edge) == 2):
            return False
        u, v = edge[0], edge[1]
        try:
            endpoints_ok = (u in vertex_set) and (v in vertex_set)
        except TypeError:
            return False
        if not endpoints_ok or u == v:
            return False
        key_edge = frozenset({u, v})
        if key_edge in seen_edges:
            return False
        seen_edges.add(key_edge)
    return True


def prefilter(spec: dict) -> bool:
    if not isinstance(spec, dict):
        return False
    for key in ("vertices", "edges"):
        if key not in spec:
            raise KeyError(f"prefilter: required key '{key}' missing from spec")

    vertex_set = _validate_prefilter_vertices(spec["vertices"])
    if vertex_set is None:
        return False
    if not _validate_prefilter_edges(spec["edges"], vertex_set):
        return False

    G = nx.Graph()
    G.add_nodes_from(spec["vertices"])
    G.add_edges_from(spec["edges"])
    if not nx.is_bipartite(G):
        return False
    if "target_tau" not in spec:
        return True
    target_tau = spec["target_tau"]
    if isinstance(target_tau, bool) or not isinstance(target_tau, int):
        return False
    try:
        tau = compute_tau(G)
    except ValueError:
        return False
    return tau == target_tau
