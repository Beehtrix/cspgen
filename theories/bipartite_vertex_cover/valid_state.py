def valid_state(spec: dict, state: dict) -> bool:
    """Returns True iff every edge in spec['edges'] has at least one endpoint in the cover."""
    cover = {v for v, included in state.items() if included}
    return all(a in cover or b in cover for a, b in spec["edges"])
