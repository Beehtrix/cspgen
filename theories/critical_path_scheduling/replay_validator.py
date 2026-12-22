"""
Pattern 3 - Solver Replay Validation for critical_path_scheduling (T2.2a).
Called by CriticalPathTheory.validate_witness() inside verifiers/gates.py during
catalog generation. NOT reachable from tools/verify_puzzle.py.

Pure Python, no solver dependency. Checks that a SAT model satisfies all
five correctness conditions for this theory:
  1. ordering covers every entity exactly once
  2. ordering respects every dependency edge
  3. critical_path is a valid directed simple path in G (checked via transitive closure)
  4. sum of durations along critical_path equals critical_path_length
  5. critical_path_length <= deadline (the deadline is met)

One-sided: catches false-SAT only. Returns False on a witness the solver
called SAT - caller must hard-fail, not certify.
"""

import networkx as nx

from theories.critical_path_scheduling.valid_state import validate_semantics
from theories.graph_utils import build_dependency_graph

_REQUIRED_SPEC = frozenset({"entities", "dependencies", "durations", "deadline"})


def _validate_replay_spec(spec: dict) -> set:
    """Validate spec boundary keys, semantics, hashable entities, and dependency endpoints."""
    if not isinstance(spec, dict):
        raise ValueError(f"spec must be a dict, got {type(spec).__name__}")
    missing = _REQUIRED_SPEC - spec.keys()
    if missing:
        raise KeyError(f"spec missing required keys: {sorted(missing, key=str)}")
    validate_semantics(spec)

    entities = spec["entities"]
    if not isinstance(entities, list):
        raise ValueError(f"spec['entities'] must be a list, got {type(entities).__name__}")
    try:
        entity_set = set(entities)
    except TypeError as err:
        raise ValueError(f"spec['entities'] contains unhashable elements: {err}") from err

    dependencies = spec["dependencies"]
    if not isinstance(dependencies, (list, tuple)):
        raise ValueError(f"spec['dependencies'] must be a list or tuple, got {type(dependencies).__name__}")
    for dep in dependencies:
        if not isinstance(dep, (list, tuple)) or len(dep) != 2:
            raise ValueError(f"dependency must be a 2-element pair, got {dep!r}")
        u, v = dep[0], dep[1]
        try:
            u_in = u in entity_set
            v_in = v in entity_set
        except TypeError as err:
            raise ValueError(f"dependency endpoints must be hashable: {dep!r}") from err
        if not u_in or not v_in:
            raise ValueError(f"dependency ({u!r}, {v!r}) references unknown entity")

    return entity_set


def _is_valid_ordering(ordering: object, entities: list, entity_set: set, dependencies: list) -> bool:
    """Check that ordering is a bijection over entities respecting all dependency edges."""
    if not isinstance(ordering, list):
        return False
    try:
        ordering_set = set(ordering)
    except TypeError:
        return False
    if len(ordering) != len(entities) or ordering_set != entity_set:
        return False
    pos = {step: i for i, step in enumerate(ordering)}
    return all(a in pos and b in pos and pos[a] < pos[b] for a, b in dependencies)


def _is_valid_critical_path(
    critical_path: object,
    critical_path_length: object,
    entity_set: set,
    spec: dict,
) -> bool:
    """Check critical_path membership, simplicity, transitive-closure continuity, weight sum, and deadline."""
    if not isinstance(critical_path, list) or not critical_path:
        return False
    if isinstance(critical_path_length, bool) or not isinstance(critical_path_length, int):
        return False
    for v in critical_path:
        try:
            in_entities = v in entity_set
        except TypeError:
            return False
        if not in_entities:
            return False
    if len(critical_path) != len(set(critical_path)):
        return False

    G = build_dependency_graph(spec)
    if not nx.is_directed_acyclic_graph(G):
        return False
    G_tc = nx.transitive_closure(G)
    for i in range(len(critical_path) - 1):
        if not G_tc.has_edge(critical_path[i], critical_path[i + 1]):
            return False

    durations = spec["durations"]
    if sum(durations[v] for v in critical_path) != critical_path_length:
        return False
    return critical_path_length <= spec["deadline"]


def replay_validator(spec: dict, model: dict) -> bool:
    entity_set = _validate_replay_spec(spec)
    if not isinstance(model, dict):
        return False

    entities = spec["entities"]
    if not _is_valid_ordering(model.get("Order", []), entities, entity_set, spec["dependencies"]):
        return False

    return _is_valid_critical_path(
        model.get("critical_path"),
        model.get("critical_path_length"),
        entity_set,
        spec,
    )
