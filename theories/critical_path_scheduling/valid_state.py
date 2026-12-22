"""
Structural state validity and operational semantics checks for critical_path_scheduling.

critical_path_scheduling has no positional state (no banks, no escort, no start/goal).
A spec encodes a DAG with durations and a deadline; there is no runtime state to validate.
valid_state exists to satisfy the TheoryBase interface and always returns True.
validate_semantics validates optional spec['semantics'] against canonical T2.2a rules.
"""

_SEMANTICS_KEYS = frozenset({
    "dependency_direction",
    "deadline_inclusive",
    "unlimited_parallelism",
})


def validate_semantics(spec: dict) -> None:
    """Validate optional spec['semantics'] against canonical critical_path_scheduling rules."""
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
    if "dependency_direction" in semantics:
        direction = semantics["dependency_direction"]
        if not isinstance(direction, str) or direction != "finish_to_start":
            raise ValueError(
                f"spec['semantics']['dependency_direction'] must be 'finish_to_start' "
                f"(unsupported semantics: {direction!r})"
            )
    for key in ("deadline_inclusive", "unlimited_parallelism"):
        if key in semantics and semantics[key] is not True:
            raise ValueError(
                f"spec['semantics'][{key!r}] must be True "
                f"(unsupported semantics: {semantics[key]!r})"
            )


def valid_state(spec: dict, state: dict) -> bool:
    return True
