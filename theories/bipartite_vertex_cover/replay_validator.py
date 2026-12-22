def validate_witness(spec: dict, model: dict) -> bool:
    """
    Verifies model['cover'] is a valid vertex cover of spec.
    Checks:
    1. model is a dict and model.get('cover') is a list of unique hashable items.
    2. All cover vertices exist in spec['vertices'].
    3. len(cover) <= spec['k'].
    4. Every edge has at least one endpoint in cover.
    Does NOT check minimality.
    """
    if not isinstance(model, dict) or not isinstance(spec, dict):
        return False
    cover = model.get("cover")
    if not isinstance(cover, list):
        return False
    try:
        vertex_set = set(spec["vertices"])
        cover_set = set(cover)
    except (KeyError, TypeError):
        return False
    if len(cover_set) != len(cover):
        return False
    if any(v not in vertex_set for v in cover):
        return False
    k = spec.get("k")
    if isinstance(k, bool) or not isinstance(k, int) or k < 0:
        return False
    if len(cover) > k:
        return False
    try:
        edges = spec["edges"]
        return all(
            isinstance(edge, (list, tuple))
            and len(edge) == 2
            and (edge[0] in cover_set or edge[1] in cover_set)
            for edge in edges
        )
    except (KeyError, TypeError):
        return False
