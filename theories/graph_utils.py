import networkx as nx


def build_dependency_graph(spec: dict) -> nx.DiGraph:
    G = nx.DiGraph()
    G.add_nodes_from(spec["entities"])
    G.add_edges_from(spec["dependencies"])
    return G
