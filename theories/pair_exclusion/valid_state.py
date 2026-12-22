"""
Single-state predation safety check for pair_exclusion.

Pure Python, no solver dependency.  Used by solver.py BFS and as a standalone
validity predicate wherever a state dict needs to be checked against spec rules.
"""


_SEMANTICS_KEYS = frozenset({
    "capacity_excludes_escort",
    "escort_suppresses_predation_on_bank_and_boat",
    "predation_undirected",
})


def validate_semantics(spec: dict) -> None:
    """Validate optional spec['semantics'] against canonical pair_exclusion rules."""
    if "semantics" not in spec:
        return
    semantics = spec["semantics"]
    if not isinstance(semantics, dict):
        raise ValueError(
            f"spec['semantics'] must be a dict, got {type(semantics).__name__}"
        )
    unknown = set(semantics.keys()) - _SEMANTICS_KEYS
    if unknown:
        raise ValueError(f"spec['semantics'] has unknown key(s): {sorted(unknown)}")
    for key, val in semantics.items():
        if val is not True:
            raise ValueError(
                f"spec['semantics'][{key!r}] must be True (unsupported semantics: {val!r})"
            )


def valid_state(spec: dict, state: dict) -> bool:
    """
    Returns True iff `state` places no predated pair on the unattended bank.
    A pair (a, b) is a violation when both a and b are on the bank where
    spec['escort'] is absent.
    Pure Python, no solver dependency.
    """
    if not isinstance(spec, dict):
        raise ValueError(f"spec must be a dict, got {type(spec).__name__}")
    for key in ("escort", "predation"):
        if key not in spec:
            raise KeyError(f"spec missing required key: '{key}'")
    if not isinstance(state, dict):
        raise ValueError(f"state must be a dict, got {type(state).__name__}")
    escort = spec["escort"]
    try:
        escort_in_state = escort in state
    except TypeError as err:
        raise ValueError(f"escort {escort!r} must be hashable: {err}") from err
    if not escort_in_state:
        raise ValueError(f"escort {escort!r} missing from state")
    predation = spec["predation"]
    if not isinstance(predation, (list, tuple)):
        raise ValueError(f"spec['predation'] must be a list or tuple, got {type(predation).__name__}")

    escort_bank = state[escort]
    for pair in predation:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError(f"predation pair must be a 2-element sequence, got {pair!r}")
        a, b = pair
        try:
            a_in = a in state
            b_in = b in state
        except TypeError as err:
            raise ValueError(f"predation endpoints {pair!r} must be hashable: {err}") from err
        if not a_in or not b_in:
            raise ValueError(f"predation pair {pair!r} references object missing from state")
        if state[a] != escort_bank and state[a] == state[b]:
            return False
    return True
