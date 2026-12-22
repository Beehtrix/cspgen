import math

from theories.weighted_exclusion.valid_state import validate_semantics


def _is_valid_finite_number(val: object) -> bool:
    return not isinstance(val, bool) and isinstance(val, (int, float)) and math.isfinite(val)


def validate_witness(spec: dict, model: dict) -> bool:
    """
    Verifies model['cover'] is a valid weighted vertex cover of spec.
    Checks:
    1. model is a dict and model.get('cover') is a list of hashable items.
    2. All cover entities exist in spec['entities'].
    3. Cover contains no duplicate entities.
    4. sum(spec['weights'][v] for v in cover) <= spec['budget'].
    5. Every conflict in spec['conflicts'] has at least one endpoint in cover.
    Does NOT check minimality.
    """
    if not isinstance(spec, dict):
        return False
    validate_semantics(spec)
    if not isinstance(model, dict):
        return False
    cover = model.get("cover")
    if not isinstance(cover, list):
        return False
    try:
        entity_set = set(spec["entities"])
        cover_set = set(cover)
    except (KeyError, TypeError):
        return False
    if len(cover_set) != len(cover):
        return False
    if any(v not in entity_set for v in cover):
        return False
    try:
        weights = spec["weights"]
        budget = spec["budget"]
        conflicts = spec["conflicts"]
        if not isinstance(weights, dict) or not isinstance(conflicts, (list, tuple)):
            return False
        if not _is_valid_finite_number(budget) or budget < 0:
            return False
        total_weight = 0.0
        for v in cover:
            w = weights[v]
            if not _is_valid_finite_number(w) or w <= 0:
                return False
            total_weight += float(w)
        if total_weight > float(budget):
            return False
        return all(
            isinstance(edge, (list, tuple))
            and len(edge) == 2
            and (edge[0] in cover_set or edge[1] in cover_set)
            for edge in conflicts
        )
    except (KeyError, TypeError, ValueError):
        return False
