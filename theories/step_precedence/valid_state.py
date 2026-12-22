"""
Structural state validity check and semantic guard for step_precedence.

step_precedence has no positional state (no banks, no escort, no start/goal).
A spec encodes a partial order over steps; there is no runtime state to validate.
valid_state() exists to satisfy the TheoryBase interface and always returns True.
validate_semantics() enforces canonical dependency direction and strict total
order semantics when the optional 'semantics' block is present.
"""

from typing import Any

_SEMANTICS_KEYS = frozenset({
    "dependency_direction",
    "strict_total_order",
})


def validate_semantics(spec: dict[str, Any]) -> None:
    """Validate optional spec['semantics'] against canonical step_precedence rules."""
    if not isinstance(spec, dict):
        raise ValueError(f"spec must be a dict, got {type(spec).__name__}")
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
        if not isinstance(direction, str) or direction != "prerequisite_before_dependent":
            raise ValueError(
                "spec['semantics']['dependency_direction'] must be "
                f"'prerequisite_before_dependent' (unsupported semantics: {direction!r})"
            )
    if "strict_total_order" in semantics:
        strict_flag = semantics["strict_total_order"]
        if strict_flag is not True:
            raise ValueError(
                "spec['semantics']['strict_total_order'] must be True "
                f"(unsupported semantics: {strict_flag!r})"
            )


def valid_state(spec: dict, state: dict) -> bool:
    return True
