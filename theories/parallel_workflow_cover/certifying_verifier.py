"""
Pattern 2 - Standalone Pure-Python Certifying Verifier for parallel_workflow_cover (T2.2b).

Validates a pre-certified spec dict (SAT, UNSAT-antichain, or UNSAT-cycle) in
polynomial time using pure Python only (zero pydantic, spec_models, solver, or
graph-library imports).

Contract (P5 [candidate-contract]):
  verify_candidate(spec: dict) -> tuple[bool, str]
  Returns (True, "") on valid certified spec, or (False, reason) on any defect.
  Never raises on malformed, missing, or unhashable inputs.
"""

from __future__ import annotations

from collections import deque


def _build_adjacency(
    entities: list[str], dependencies: list[list[str]]
) -> dict[str, list[str]]:
    """Build adjacency map {u: [v, ...]} from validated entities and dependencies."""
    adj: dict[str, list[str]] = {v: [] for v in entities}
    for u, v in dependencies:
        adj[u].append(v)
    return adj


def _is_acyclic(entities: list[str], adj: dict[str, list[str]]) -> bool:
    """Return True iff the directed graph (entities, adj) is a DAG (Kahn's algorithm)."""
    in_degree: dict[str, int] = {v: 0 for v in entities}
    for u in entities:
        for v in adj[u]:
            in_degree[v] += 1

    queue = deque(v for v in entities if in_degree[v] == 0)
    visited_count = 0
    while queue:
        u = queue.popleft()
        visited_count += 1
        for v in adj[u]:
            in_degree[v] -= 1
            if in_degree[v] == 0:
                queue.append(v)

    return visited_count == len(entities)


def _reachable_from(start: str, adj: dict[str, list[str]]) -> set[str]:
    """Return the set of vertices reachable from start via >= 1 directed edges."""
    visited: set[str] = set()
    stack = list(adj.get(start, ()))
    while stack:
        node = stack.pop()
        if node not in visited:
            visited.add(node)
            stack.extend(adj.get(node, ()))
    return visited


def _check_antichain_incomparable(
    members: list[str], adj: dict[str, list[str]], label: str
) -> tuple[bool, str]:
    """Verify all pairs in members are mutually unreachable in the dependency graph."""
    member_set = set(members)
    for m in members:
        comparable = _reachable_from(m, adj) & member_set
        if comparable:
            return (
                False,
                f"{label} is not an antichain: {m!r} can reach "
                f"{sorted(comparable, key=str)!r}",
            )
    return True, ""


def _validate_base_entities(spec: dict) -> tuple[bool, str, list[str], set[str]]:
    """Validate entities list: non-empty list of unique non-empty strings."""
    entities = spec["entities"]
    if not isinstance(entities, list) or not entities:
        return False, "'entities' must be a non-empty list", [], set()

    for i, item in enumerate(entities):
        if not isinstance(item, str) or not item:
            return (
                False,
                f"entities[{i}] must be a non-empty str, got {item!r}",
                [],
                set(),
            )

    entity_set = set(entities)
    if len(entity_set) != len(entities):
        return False, "'entities' contains duplicate entries", [], set()

    return True, "", entities, entity_set


def _validate_base_dependencies(
    spec: dict, entity_set: set[str]
) -> tuple[bool, str, list[list[str]], set[tuple[str, str]]]:
    """Validate dependencies: list of unique [u, v] pairs in entity_set without self-loops."""
    dependencies = spec["dependencies"]
    if not isinstance(dependencies, list):
        return (
            False,
            f"'dependencies' must be a list, got {type(dependencies).__name__}",
            [],
            set(),
        )

    clean_deps: list[list[str]] = []
    dep_pairs: set[tuple[str, str]] = set()
    for i, dep in enumerate(dependencies):
        if not (isinstance(dep, (list, tuple)) and len(dep) == 2):
            return False, f"dependencies[{i}] must be a 2-element [u, v], got {dep!r}", [], set()
        u, v = dep[0], dep[1]
        if not isinstance(u, str) or not isinstance(v, str):
            return False, f"dependencies[{i}] endpoints must be strings, got {dep!r}", [], set()
        if u not in entity_set or v not in entity_set:
            return False, f"dependencies[{i}] ({u!r}, {v!r}) references unknown entity", [], set()
        if u == v:
            return False, f"dependencies[{i}] contains self-loop ({u!r}, {v!r})", [], set()
        if (u, v) in dep_pairs:
            return False, f"duplicate directed dependency ({u!r}, {v!r})", [], set()
        dep_pairs.add((u, v))
        clean_deps.append([u, v])

    return True, "", clean_deps, dep_pairs


def _validate_base_scalars(spec: dict, entity_count: int) -> tuple[bool, str]:
    """Validate workers, sat, and optional n scalar fields."""
    workers = spec["workers"]
    if isinstance(workers, bool) or not isinstance(workers, int) or workers < 1:
        return False, f"'workers' must be an int >= 1 (bool excluded), got {workers!r}"

    sat = spec["sat"]
    if not isinstance(sat, bool):
        return False, f"'sat' must be a bool, got {sat!r}"

    n = spec.get("n")
    if n is not None:
        if isinstance(n, bool) or not isinstance(n, int):
            return False, f"'n' must be an int (bool excluded), got {n!r}"
        if n != entity_count:
            return False, f"'n' ({n}) does not match len(entities) ({entity_count})"

    return True, ""


def _validate_cover_lists(
    raw_cover: object, label: str
) -> tuple[bool, str, list[list[str]]]:
    """Validate a cover field is a non-empty list of non-empty lists of strings."""
    if not isinstance(raw_cover, list) or not raw_cover:
        return False, f"{label} must be a non-empty list", []

    cleaned: list[list[str]] = []
    for i, chain in enumerate(raw_cover):
        if not isinstance(chain, list) or not chain:
            return False, f"{label}[{i}] must be a non-empty list", []
        for j, item in enumerate(chain):
            if not isinstance(item, str) or not item:
                return (
                    False,
                    f"{label}[{i}][{j}] must be a non-empty str, got {item!r}",
                    [],
                )
        cleaned.append(chain)
    return True, "", cleaned


def _verify_sat_cover(
    spec: dict,
    entities: list[str],
    entity_set: set[str],
    adj: dict[str, list[str]],
    workers: int,
) -> tuple[bool, str]:
    """Validate sat_certificate and Chain_cover on SAT branch."""
    sat_cert = spec.get("sat_certificate")
    if not isinstance(sat_cert, dict):
        return False, "'sat_certificate' must be a dict on SAT spec"
    if sat_cert.get("type") != "chain_cover":
        return (
            False,
            f"sat_certificate.type must be 'chain_cover', got {sat_cert.get('type')!r}",
        )

    ok, msg, cert_cover = _validate_cover_lists(
        sat_cert.get("cover"), "sat_certificate.cover"
    )
    if not ok:
        return False, msg

    ok, msg, chain_cover = _validate_cover_lists(spec.get("Chain_cover"), "Chain_cover")
    if not ok:
        return False, msg

    if len(cert_cover) != len(chain_cover) or {tuple(c) for c in cert_cover} != {
        tuple(c) for c in chain_cover
    }:
        return False, "Chain_cover does not match sat_certificate.cover"

    if len(chain_cover) > workers:
        return False, f"Chain_cover length {len(chain_cover)} exceeds workers {workers}"

    covered = [v for chain in chain_cover for v in chain]
    if len(covered) != len(entities) or set(covered) != entity_set:
        return False, "Chain_cover does not partition entities exactly without duplicates"

    for chain in chain_cover:
        for i in range(len(chain) - 1):
            u, v = chain[i], chain[i + 1]
            if v not in _reachable_from(u, adj):
                return (
                    False,
                    f"chain {chain!r} consecutive pair ({u!r}, {v!r}) has no directed path",
                )

    return True, ""


def _verify_sat_order(
    spec: dict,
    entities: list[str],
    entity_set: set[str],
    dep_pairs: set[tuple[str, str]],
) -> tuple[bool, str]:
    """Validate Order is a topological permutation of entities."""
    order = spec.get("Order")
    if not isinstance(order, list):
        return False, "'Order' must be a list on SAT spec"
    for i, item in enumerate(order):
        if not isinstance(item, str) or not item:
            return False, f"Order[{i}] must be a non-empty str, got {item!r}"
    if len(order) != len(entities) or set(order) != entity_set:
        return False, "'Order' must be an exact permutation of entities"

    pos = {name: i for i, name in enumerate(order)}
    for a, b in dep_pairs:
        if pos[a] >= pos[b]:
            return False, f"Order violates dependency ({a!r}, {b!r})"
    return True, ""


def _verify_sat_antichain(
    spec: dict,
    entity_set: set[str],
    adj: dict[str, list[str]],
    workers: int,
) -> tuple[bool, str]:
    """Validate optional Antichain_size and Antichain_members on SAT branch."""
    ac_size = spec.get("Antichain_size")
    ac_members = spec.get("Antichain_members")
    if ac_size is None and ac_members is None:
        return True, ""
    if (ac_size is None) != (ac_members is None):
        return False, "Antichain_size and Antichain_members must both be None or both present"

    if isinstance(ac_size, bool) or not isinstance(ac_size, int) or ac_size < 1:
        return False, f"'Antichain_size' must be an int >= 1, got {ac_size!r}"
    if not isinstance(ac_members, list) or not ac_members:
        return False, "'Antichain_members' must be a non-empty list"
    for i, item in enumerate(ac_members):
        if not isinstance(item, str) or not item:
            return False, f"Antichain_members[{i}] must be a non-empty str, got {item!r}"

    member_set = set(ac_members)
    if len(member_set) != len(ac_members):
        return False, "'Antichain_members' contains duplicate entries"
    if not member_set.issubset(entity_set):
        return False, "'Antichain_members' contains entity not in entities"
    if ac_size != len(ac_members):
        return (
            False,
            f"Antichain_size ({ac_size}) != len(Antichain_members) ({len(ac_members)})",
        )
    if ac_size > workers:
        return False, f"Antichain_size ({ac_size}) exceeds workers ({workers}) on SAT spec"

    return _check_antichain_incomparable(ac_members, adj, "Antichain_members")


def _verify_sat(
    spec: dict,
    entities: list[str],
    entity_set: set[str],
    dep_pairs: set[tuple[str, str]],
    adj: dict[str, list[str]],
    workers: int,
) -> tuple[bool, str]:
    """Validate all SAT-branch invariants."""
    if spec.get("unsat_certificate") is not None:
        return False, "SAT spec must have unsat_certificate=None"

    ok, msg = _verify_sat_cover(spec, entities, entity_set, adj, workers)
    if not ok:
        return False, msg

    ok, msg = _verify_sat_order(spec, entities, entity_set, dep_pairs)
    if not ok:
        return False, msg

    return _verify_sat_antichain(spec, entity_set, adj, workers)


def _verify_unsat_antichain(
    spec: dict,
    entities: list[str],
    entity_set: set[str],
    adj: dict[str, list[str]],
    workers: int,
    unsat_cert: dict,
) -> tuple[bool, str]:
    """Validate UNSAT-antichain certificate and optional Antichain_size/Antichain_members."""
    if not _is_acyclic(entities, adj):
        return False, "antichain certificate is invalid for a cyclic dependency graph"

    members = unsat_cert.get("members")
    if not isinstance(members, list) or not members:
        return False, "unsat_certificate.members must be a non-empty list"
    for i, item in enumerate(members):
        if not isinstance(item, str) or not item:
            return False, f"unsat_certificate.members[{i}] must be a non-empty str, got {item!r}"

    member_set = set(members)
    if len(member_set) != len(members):
        return False, "unsat_certificate.members contains duplicate entries"
    if not member_set.issubset(entity_set):
        return False, "unsat_certificate.members contains entity not in entities"
    if len(members) <= workers:
        return (
            False,
            f"unsat_certificate.members size ({len(members)}) must exceed workers ({workers})",
        )

    ok, msg = _check_antichain_incomparable(members, adj, "unsat_certificate.members")
    if not ok:
        return False, msg

    ac_size = spec.get("Antichain_size")
    ac_members = spec.get("Antichain_members")
    if (ac_size is None) != (ac_members is None):
        return False, "Antichain_size and Antichain_members must both be None or both present"
    if ac_size is not None:
        if isinstance(ac_size, bool) or not isinstance(ac_size, int):
            return False, f"'Antichain_size' must be an int, got {ac_size!r}"
        if ac_size != len(members):
            return (
                False,
                f"Antichain_size ({ac_size}) != len(unsat_certificate.members) ({len(members)})",
            )
    if ac_members is not None:
        if not isinstance(ac_members, list) or any(not isinstance(m, str) for m in ac_members):
            return False, "'Antichain_members' must be a list of strings"
        if len(ac_members) != len(set(ac_members)) or set(ac_members) != member_set:
            return False, "Antichain_members does not match unsat_certificate.members"

    return True, ""


def _verify_unsat_cycle(
    spec: dict,
    dep_pairs: set[tuple[str, str]],
    unsat_cert: dict,
) -> tuple[bool, str]:
    """Validate UNSAT-cycle certificate: non-empty simple continuous cycle in dependencies."""
    if spec.get("Antichain_size") is not None or spec.get("Antichain_members") is not None:
        return False, "Antichain_size and Antichain_members must be None on cycle UNSAT"

    cycle = unsat_cert.get("cycle")
    if not isinstance(cycle, list) or not cycle:
        return False, "unsat_certificate.cycle must be a non-empty list"

    # Pass 1: validate structure, string endpoints, and membership in dependencies
    for i, edge in enumerate(cycle):
        if not (isinstance(edge, (list, tuple)) and len(edge) == 2):
            return (
                False,
                f"unsat_certificate.cycle[{i}] must be a 2-element [u, v], got {edge!r}",
            )
        u, v = edge[0], edge[1]
        if not isinstance(u, str) or not isinstance(v, str):
            return (
                False,
                f"unsat_certificate.cycle[{i}] endpoints must be strings, got {edge!r}",
            )
        if (u, v) not in dep_pairs:
            return (
                False,
                f"unsat_certificate.cycle edge ({u!r}, {v!r}) is not in dependencies",
            )

    # Pass 2: verify continuity and simplicity
    k = len(cycle)
    for i in range(k):
        if cycle[i][1] != cycle[(i + 1) % k][0]:
            return (
                False,
                f"unsat_certificate.cycle is not continuous at index {i}: "
                f"{cycle[i]!r} -> {cycle[(i + 1) % k]!r}",
            )

    start_nodes = [edge[0] for edge in cycle]
    if len(start_nodes) != len(set(start_nodes)):
        return False, "unsat_certificate.cycle must be simple (no repeated start vertices)"

    return True, ""


def _verify_unsat(
    spec: dict,
    entities: list[str],
    entity_set: set[str],
    dep_pairs: set[tuple[str, str]],
    adj: dict[str, list[str]],
    workers: int,
) -> tuple[bool, str]:
    """Validate all UNSAT-branch invariants."""
    if spec.get("sat_certificate") is not None:
        return False, "UNSAT spec must have sat_certificate=None"
    if spec.get("Chain_cover") is not None or spec.get("Order") is not None:
        return False, "UNSAT spec must have Chain_cover=None and Order=None"

    unsat_cert = spec.get("unsat_certificate")
    if not isinstance(unsat_cert, dict):
        return False, "'unsat_certificate' must be a dict on UNSAT spec"

    cert_type = unsat_cert.get("type")
    if cert_type == "antichain":
        return _verify_unsat_antichain(
            spec, entities, entity_set, adj, workers, unsat_cert
        )
    if cert_type == "cycle":
        return _verify_unsat_cycle(spec, dep_pairs, unsat_cert)
    return False, f"unsat_certificate.type must be 'antichain' or 'cycle', got {cert_type!r}"


def verify_candidate(spec: dict) -> tuple[bool, str]:
    """
    Validate a pre-certified parallel_workflow_cover spec dict.

    Returns (True, "") on pass, or (False, reason) on any validation failure.
    Never raises on malformed or unhashable inputs (P5 [candidate-contract]).
    """
    if not isinstance(spec, dict):
        return False, f"spec must be a dict, got {type(spec).__name__}"

    for key in ("entities", "dependencies", "workers", "sat"):
        if key not in spec:
            return False, f"spec missing required key: '{key}'"

    ok, msg, entities, entity_set = _validate_base_entities(spec)
    if not ok:
        return False, msg

    ok, msg, clean_deps, dep_pairs = _validate_base_dependencies(spec, entity_set)
    if not ok:
        return False, msg

    ok, msg = _validate_base_scalars(spec, len(entities))
    if not ok:
        return False, msg

    adj = _build_adjacency(entities, clean_deps)
    workers = spec["workers"]
    if spec["sat"] is True:
        return _verify_sat(spec, entities, entity_set, dep_pairs, adj, workers)
    return _verify_unsat(spec, entities, entity_set, dep_pairs, adj, workers)
