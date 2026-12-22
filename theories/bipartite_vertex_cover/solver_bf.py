"""
Brute-force subset enumeration cross-check for bipartite_vertex_cover (T1.1).

Orthogonality properties vs. NetworkX (primary) and Z3 (secondary):
  - No NetworkX calls, no graph objects, no matching algorithm
  - No Z3 or external solver dependencies - pure Python stdlib only
  - Covers vertex cover by exhaustive subset search in increasing size order,
    not via Koenig's theorem or LP/ILP

Intended use: offline certification cross-check for small instances.
Time complexity: O(C(n, k+1) * m), exponential in n.
Practical for n <= BF_CAP=15; catalog instances are n <= 8.
"""

from collections import deque
from itertools import combinations

from theories.base import SolveResult, SpecContractError

_REQUIRED = frozenset({"vertices", "edges", "k"})
BF_CAP = 15


def _validate_edges(raw_edges: object, vertex_set: set) -> list[tuple]:
    """Validate edges list, arity, hashability, referential integrity, self-loops, and duplicates."""
    if not isinstance(raw_edges, (list, tuple)):
        raise ValueError("solve_bf: 'edges' must be a list")

    seen_edges: set[frozenset] = set()
    edges: list[tuple] = []
    for edge in raw_edges:
        if not isinstance(edge, (list, tuple)) or len(edge) != 2:
            raise ValueError(f"solve_bf: edge must be a 2-element sequence, got {edge!r}")
        u, v = edge[0], edge[1]
        try:
            u_in = u in vertex_set
            v_in = v in vertex_set
        except TypeError as err:
            raise ValueError(f"solve_bf: unhashable endpoint in edge {edge!r}: {err}") from err
        if not u_in or not v_in:
            raise ValueError(f"solve_bf: edge ({u!r}, {v!r}) references undeclared vertex")
        if u == v:
            raise ValueError(f"solve_bf: self-loop ({u!r}, {v!r}) is not allowed")
        key = frozenset({u, v})
        if key in seen_edges:
            raise ValueError(f"solve_bf: duplicate edge ({u!r}, {v!r})")
        seen_edges.add(key)
        edges.append((u, v))
    return edges


def _check_bipartite(vertices: list, edges: list[tuple]) -> None:
    """Pure-Python BFS 2-coloring check (no NetworkX dependency)."""
    adj: dict = {u: [] for u in vertices}
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    color: dict = {}
    for start in vertices:
        if start in color:
            continue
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
                    raise SpecContractError("bipartite_vertex_cover.solve_bf: graph is not bipartite")


def _validate_spec(spec: dict) -> tuple[list, list, int]:
    """Validate boundary schema, relational integrity, and domain constraints."""
    if not isinstance(spec, dict):
        raise ValueError(f"solve_bf: spec must be a dict, got {type(spec).__name__}")
    missing = _REQUIRED - spec.keys()
    if missing:
        raise KeyError(f"solve_bf: spec missing required keys {sorted(missing)}")

    raw_vertices = spec["vertices"]
    if not isinstance(raw_vertices, list):
        raise ValueError("solve_bf: 'vertices' must be a list")

    try:
        vertex_set = set(raw_vertices)
    except TypeError as err:
        raise ValueError(f"solve_bf: unhashable element in vertices: {err}") from err

    if len(vertex_set) != len(raw_vertices):
        raise ValueError("solve_bf: duplicate entries in 'vertices'")

    k = spec["k"]
    if isinstance(k, bool) or not isinstance(k, int):
        raise ValueError(f"solve_bf: 'k' must be an integer, not {type(k).__name__}")
    if k < 0:
        raise ValueError(f"solve_bf: 'k' must be >= 0, got {k}")

    edges = _validate_edges(spec["edges"], vertex_set)
    _check_bipartite(raw_vertices, edges)
    return list(raw_vertices), edges, k


def _covers_all_edges(subset_set: frozenset, edges: list[tuple]) -> bool:
    """Return True iff every edge has at least one endpoint in subset_set."""
    return all(u in subset_set or v in subset_set for u, v in edges)


def solve_bf(spec: dict) -> SolveResult:
    """
    Cross-check solver via exhaustive subset enumeration.

    Enumerates subsets of vertices in increasing size order (0, 1, ..., n).
    Finds the minimum cover size tau and compares against k.

    Returns SolveResult with formal_record containing:
      SAT:   {"sat": True,  "tau": int, "cover": list}
      UNSAT: {"sat": False, "tau": int}
    """
    vertices, edges, k = _validate_spec(spec)
    n = len(vertices)

    if n > BF_CAP:
        raise RuntimeError(
            f"solve_bf: instance size n={n} exceeds BF_CAP={BF_CAP}; "
            "use the primary NX solver for large instances"
        )

    if not edges:
        tau = 0
        if tau <= k:
            return SolveResult(
                sat=True,
                model={"cover": []},
                formal_record={"sat": True, "tau": 0, "cover": []},
            )
        return SolveResult(
            sat=False,
            model=None,
            formal_record={"sat": False, "tau": 0},
        )

    for size in range(0, n + 1):
        for subset in combinations(vertices, size):
            subset_set = frozenset(subset)
            if _covers_all_edges(subset_set, edges):
                if size <= k:
                    sorted_cover = sorted(subset, key=str)
                    return SolveResult(
                        sat=True,
                        model={"cover": sorted_cover},
                        formal_record={"sat": True, "tau": size, "cover": sorted_cover},
                    )
                return SolveResult(
                    sat=False,
                    model=None,
                    formal_record={"sat": False, "tau": size},
                )

    return SolveResult(
        sat=False,
        model=None,
        formal_record={"sat": False, "tau": n},
    )
