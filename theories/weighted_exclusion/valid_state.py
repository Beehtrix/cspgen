_SEMANTICS_KEYS = frozenset({
    "budget_inclusive",
    "conflicts_undirected",
    "cover_requirement",
})


def validate_semantics(spec: dict) -> None:
    """Validate optional spec['semantics'] against canonical weighted_exclusion rules."""
    if "semantics" not in spec:
        return
    semantics = spec["semantics"]
    if not isinstance(semantics, dict):
        raise ValueError(
            f"spec['semantics'] must be a dict, got {type(semantics).__name__}"
        )
    unknown = set(semantics.keys()) - _SEMANTICS_KEYS
    if unknown:
        raise ValueError(
            f"spec['semantics'] has unknown key(s): {sorted(unknown, key=str)}"
        )
    for key in ("budget_inclusive", "conflicts_undirected"):
        if key in semantics and semantics[key] is not True:
            raise ValueError(
                f"spec['semantics'][{key!r}] must be True "
                f"(unsupported semantics: {semantics[key]!r})"
            )
    if "cover_requirement" in semantics:
        cover_req = semantics["cover_requirement"]
        if (
            not isinstance(cover_req, str)
            or cover_req != "at_least_one_endpoint_per_conflict"
        ):
            raise ValueError(
                "spec['semantics']['cover_requirement'] must be "
                "'at_least_one_endpoint_per_conflict' "
                f"(unsupported semantics: {cover_req!r})"
            )


def valid_state(spec: dict, state: dict) -> bool:
    """Returns True iff every conflict in spec['conflicts'] has at least one covered endpoint."""
    cover = {v for v, included in state.items() if included}
    return all(a in cover or b in cover for a, b in spec['conflicts'])
