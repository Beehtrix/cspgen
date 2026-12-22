"""
Independent Z3/SMT cross-check solver for bipartite_vertex_cover (T1.1).

Paradigm: 0/1 integer program formulation.
Orthogonality vs. NetworkX: no matching, no graph objects, no Koenig's theorem
application. Directly minimises a vertex cover via ILP over {0,1} decision variables.

Formulation:
  x_v in {0, 1} for each vertex v
  x_u + x_v >= 1   for each edge (u, v)  - coverage constraint
  minimise sum(x_v)

SAT iff min(sum(x_v)) <= k.

SAT certificate: cover = {v : x_v = 1 in optimal model}
UNSAT:  min cover size tau > k
"""

from collections import deque

from z3 import Int, Optimize
from z3 import sat as _z3_sat
from z3 import unknown as _z3_unknown

from theories.base import SolveResult, SpecContractError

_REQUIRED = frozenset({"vertices", "edges", "k"})


def _validate_edges(raw_edges: object, vertex_set: set) -> list[tuple]:
    """Validate edges list, arity, hashability, referential integrity, self-loops, and duplicates."""
    if not isinstance(raw_edges, (list, tuple)):
        raise TypeError("solve_z3: 'edges' must be a list")

    seen_edges: set[frozenset] = set()
    edges: list[tuple] = []
    for edge in raw_edges:
        if not isinstance(edge, (list, tuple)) or len(edge) != 2:
            raise ValueError(f"solve_z3: edge must be a 2-element sequence, got {edge!r}")
        u, v = edge[0], edge[1]
        try:
            u_in = u in vertex_set
            v_in = v in vertex_set
        except TypeError as err:
            raise ValueError(f"solve_z3: unhashable endpoint in edge {edge!r}: {err}") from err
        if not u_in or not v_in:
            raise ValueError(f"solve_z3: edge ({u!r}, {v!r}) references undeclared vertex")
        if u == v:
            raise ValueError(f"solve_z3: self-loop ({u!r}, {v!r}) is not allowed")
        key = frozenset({u, v})
        if key in seen_edges:
            raise ValueError(f"solve_z3: duplicate edge ({u!r}, {v!r})")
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
                    raise SpecContractError("bipartite_vertex_cover.solve_z3: graph is not bipartite")


def _validate_spec(spec: dict) -> tuple[list, list, int]:
    """Validate boundary schema, relational integrity, and domain constraints."""
    if not isinstance(spec, dict):
        raise TypeError(f"solve_z3: spec must be a dict, got {type(spec).__name__}")
    missing = _REQUIRED - spec.keys()
    if missing:
        raise KeyError(f"solve_z3: spec missing required keys {sorted(missing)}")

    raw_vertices = spec["vertices"]
    if not isinstance(raw_vertices, list):
        raise TypeError("solve_z3: 'vertices' must be a list")

    try:
        vertex_set = set(raw_vertices)
    except TypeError as err:
        raise ValueError(f"solve_z3: unhashable element in vertices: {err}") from err

    if len(vertex_set) != len(raw_vertices):
        raise ValueError("solve_z3: duplicate entries in 'vertices'")

    k = spec["k"]
    if isinstance(k, bool) or not isinstance(k, int):
        raise TypeError(f"solve_z3: 'k' must be an integer, not {type(k).__name__}")
    if k < 0:
        raise ValueError(f"solve_z3: 'k' must be >= 0, got {k}")

    edges = _validate_edges(spec["edges"], vertex_set)
    _check_bipartite(raw_vertices, edges)
    return list(raw_vertices), edges, k


def solve_z3(spec: dict) -> SolveResult:
    """
    Find a minimum vertex cover via Z3 integer optimisation.

    Returns SolveResult with formal_record containing:
      SAT:   {"sat": True,  "tau": int, "cover": list}
      UNSAT: {"sat": False, "tau": int}

    Raises RuntimeError if Z3 returns unknown (P2 [z3-tristate]).
    """
    vertices, edges, k = _validate_spec(spec)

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

    x = {v: Int(f"x_{i}") for i, v in enumerate(vertices)}
    opt = Optimize()

    # Domain: each x_v in {0, 1}
    for v in vertices:
        opt.add(x[v] >= 0)
        opt.add(x[v] <= 1)

    # Coverage: for each edge (u, v) at least one endpoint is selected
    for u, v in edges:
        opt.add(x[u] + x[v] >= 1)

    # Build sum expression using Z3 arithmetic (avoid Python sum() with Z3 objects)
    cover_size_expr = x[vertices[0]]
    for v in vertices[1:]:
        cover_size_expr = cover_size_expr + x[v]
    opt.minimize(cover_size_expr)

    result = opt.check()

    if result == _z3_unknown:
        raise RuntimeError(f"Z3 solver returned unknown: {opt.reason_unknown()}")

    if result != _z3_sat:
        # Coverage constraints are always satisfiable (k = |V| is a trivial cover).
        # This branch signals an unexpected Z3 encoding fault.
        raise RuntimeError("Z3 solver returned UNSAT for vertex cover encoding; this is an encoding error")

    m = opt.model()
    cover = [v for v in vertices if m.eval(x[v], model_completion=True).as_long() == 1]
    tau = len(cover)

    if tau <= k:
        sorted_cover = sorted(cover, key=str)
        return SolveResult(
            sat=True,
            model={"cover": sorted_cover},
            formal_record={"sat": True, "tau": tau, "cover": sorted_cover},
        )

    return SolveResult(
        sat=False,
        model=None,
        formal_record={"sat": False, "tau": tau},
    )
