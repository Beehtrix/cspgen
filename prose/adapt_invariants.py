"""Per-theory pre-extract invariant hooks for adapt (L3+) prose verification."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from typing import Any

from prose.prose_params import UnsupportedParameterCombinationError

PreExtractInvariantFn = Callable[[str, dict[str, Any], dict[str, str]], None]

_NUM_WORDS: dict[int, str] = {
    0: "zero",
    1: "one",
    2: "two",
    3: "three",
    4: "four",
    5: "five",
    6: "six",
    7: "seven",
    8: "eight",
    9: "nine",
    10: "ten",
}


def _require(condition: bool, message: str) -> None:
    """Raise AssertionError when condition is false (stays active under python -O)."""
    if not condition:
        raise AssertionError(message)


def _format_number_candidates(value: int | float) -> tuple[str, str]:
    """Return (digit_str, word_str) representations for a scalar numeric value."""
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value), _NUM_WORDS.get(value, "")
    if isinstance(value, float) and value.is_integer():
        int_val = int(value)
        return str(int_val), _NUM_WORDS.get(int_val, "")
    return f"{value:g}", ""


def _require_number_present(text: str, value: int | float, label: str) -> None:
    digit_str, word_str = _format_number_candidates(value)
    has_digit = bool(
        re.search(rf"(?<![A-Za-z0-9_.]){re.escape(digit_str)}(?![A-Za-z0-9_])", text)
    )
    has_word = bool(
        word_str and re.search(rf"\b{re.escape(word_str)}\b", text, re.IGNORECASE)
    )
    _require(
        has_digit or has_word,
        f"{label} {value} missing (neither digit nor word found)",
    )


def _require_entities_present(
    text: str,
    items: Sequence[Any],
    name_map: dict[str, str],
    label: str,
) -> None:
    for item in items:
        mapped = name_map.get(str(item), str(item))
        _require(mapped in text, f"{label} dropped: {mapped}")


def _require_pair_endpoints_present(
    text: str,
    pairs: Sequence[Sequence[Any]],
    name_map: dict[str, str],
) -> None:
    for pair in pairs:
        if len(pair) != 2:
            continue
        first = name_map.get(str(pair[0]), str(pair[0]))
        second = name_map.get(str(pair[1]), str(pair[1]))
        _require(first in text, f"Entity dropped: {first}")
        _require(second in text, f"Entity dropped: {second}")


def _check_pair_exclusion(
    adapted_text: str,
    spec: dict[str, Any],
    name_map: dict[str, str],
) -> None:
    escort = spec.get("escort", "")
    thematic_escort = name_map.get(escort, escort)
    if thematic_escort:
        _require(thematic_escort in adapted_text, f"Escort dropped: {thematic_escort}")

    _require_entities_present(adapted_text, spec.get("objects", []), name_map, "Object")
    _require_pair_endpoints_present(adapted_text, spec.get("predation", []), name_map)

    cap_int = spec.get("capacity")
    if cap_int is not None:
        _require_number_present(adapted_text, cap_int, "Capacity")


def _check_step_precedence(
    adapted_text: str,
    spec: dict[str, Any],
    name_map: dict[str, str],
) -> None:
    _require_entities_present(adapted_text, spec.get("entities", []), name_map, "Entity")
    _require_pair_endpoints_present(adapted_text, spec.get("dependencies", []), name_map)


def _check_critical_path_scheduling(
    adapted_text: str,
    spec: dict[str, Any],
    name_map: dict[str, str],
) -> None:
    _require_entities_present(adapted_text, spec.get("entities", []), name_map, "Entity")
    _require_pair_endpoints_present(adapted_text, spec.get("dependencies", []), name_map)
    for ent, dur in spec.get("durations", {}).items():
        _require_number_present(adapted_text, dur, f"Duration for {ent}")
    deadline = spec.get("deadline")
    if deadline is not None:
        _require_number_present(adapted_text, deadline, "Deadline")


def _check_bipartite_vertex_cover(
    adapted_text: str,
    spec: dict[str, Any],
    name_map: dict[str, str],
) -> None:
    _require_entities_present(adapted_text, spec.get("vertices", []), name_map, "Vertex")
    _require_pair_endpoints_present(adapted_text, spec.get("edges", []), name_map)
    budget_k = spec.get("k")
    if budget_k is not None:
        _require_number_present(adapted_text, budget_k, "Cover budget k")


def _check_weighted_exclusion(
    adapted_text: str,
    spec: dict[str, Any],
    name_map: dict[str, str],
) -> None:
    _require_entities_present(adapted_text, spec.get("entities", []), name_map, "Entity")
    _require_pair_endpoints_present(adapted_text, spec.get("conflicts", []), name_map)
    for ent, weight in spec.get("weights", {}).items():
        _require_number_present(adapted_text, weight, f"Weight for {ent}")
    budget = spec.get("budget")
    if budget is not None:
        _require_number_present(adapted_text, budget, "Budget")


def _check_parallel_workflow_cover(
    adapted_text: str,
    spec: dict[str, Any],
    name_map: dict[str, str],
) -> None:
    _require_entities_present(adapted_text, spec.get("entities", []), name_map, "Entity")
    _require_pair_endpoints_present(adapted_text, spec.get("dependencies", []), name_map)
    workers = spec.get("workers")
    if workers is not None:
        _require_number_present(adapted_text, workers, "Workers")


def _check_binary_clause_logic(
    adapted_text: str,
    spec: dict[str, Any],
    name_map: dict[str, str],
) -> None:
    _require_entities_present(
        adapted_text, spec.get("propositions", []), name_map, "Proposition"
    )


def _check_temporal_clause_logic(
    adapted_text: str,
    spec: dict[str, Any],
    name_map: dict[str, str],
) -> None:
    _require_entities_present(
        adapted_text, spec.get("propositions", []), name_map, "Proposition"
    )
    horizon = spec.get("horizon")
    if horizon is not None:
        _require_number_present(adapted_text, horizon, "Horizon")


PRE_EXTRACT_INVARIANTS: dict[str, PreExtractInvariantFn] = {
    "pair_exclusion": _check_pair_exclusion,
    "step_precedence": _check_step_precedence,
    "critical_path_scheduling": _check_critical_path_scheduling,
    "bipartite_vertex_cover": _check_bipartite_vertex_cover,
    "weighted_exclusion": _check_weighted_exclusion,
    "parallel_workflow_cover": _check_parallel_workflow_cover,
    "binary_clause_logic": _check_binary_clause_logic,
    "temporal_clause_logic": _check_temporal_clause_logic,
}


def run_pre_extract_invariants(
    adapted_text: str,
    spec: dict[str, Any],
    theme_data: dict[str, Any],
    theory_name: str | None = None,
) -> None:
    """Verify adapted prose retains required theory entities and scalar bounds."""
    resolved_theory = theory_name or str(spec.get("theory") or "pair_exclusion")
    if resolved_theory not in PRE_EXTRACT_INVARIANTS:
        raise UnsupportedParameterCombinationError(
            f"No pre-extract invariant hook registered for theory {resolved_theory!r}."
        )
    name_map: dict[str, str] = theme_data.get("name_map", {})
    PRE_EXTRACT_INVARIANTS[resolved_theory](adapted_text, spec, name_map)
