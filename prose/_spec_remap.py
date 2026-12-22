"""Pure entity-remapping helper for themed spec equivalence checks."""

from __future__ import annotations

import copy
from typing import Any

_ENTITY_LIST_FIELDS: tuple[str, ...] = (
    "objects",
    "entities",
    "vertices",
    "left",
    "right",
    "tasks",
    "steps",
    "propositions",
    "items",
)
_PAIR_LIST_FIELDS: tuple[str, ...] = (
    "predation",
    "dependencies",
    "edges",
    "conflicts",
)
_ENTITY_DICT_FIELDS: tuple[str, ...] = (
    "start",
    "goal",
    "durations",
    "weights",
)


def _remap_name(value: Any, name_map: dict[str, str]) -> Any:
    if isinstance(value, str):
        return name_map.get(value, value)
    return value


def _remap_literal(lit: Any, name_map: dict[str, str]) -> Any:
    if not isinstance(lit, dict):
        return copy.deepcopy(lit)
    remapped = copy.deepcopy(lit)
    if "var" in remapped:
        remapped["var"] = _remap_name(remapped["var"], name_map)
    return remapped


def _remap_clause(clause: Any, name_map: dict[str, str]) -> Any:
    if not isinstance(clause, dict):
        return copy.deepcopy(clause)
    remapped = copy.deepcopy(clause)
    if "lit" in remapped:
        remapped["lit"] = _remap_literal(remapped["lit"], name_map)
    if "ante" in remapped:
        remapped["ante"] = _remap_literal(remapped["ante"], name_map)
    if "cons" in remapped:
        remapped["cons"] = _remap_literal(remapped["cons"], name_map)
    if isinstance(remapped.get("literals"), list):
        remapped["literals"] = [_remap_literal(lit, name_map) for lit in remapped["literals"]]
    return remapped


def remap_spec_entities(spec: dict[str, Any], name_map: dict[str, str]) -> dict[str, Any]:
    """Return a deep copy of spec with all entity/proposition identifiers remapped via name_map."""
    remapped = copy.deepcopy(spec)
    if not name_map:
        return remapped

    for field in _ENTITY_LIST_FIELDS:
        val = remapped.get(field)
        if isinstance(val, list):
            remapped[field] = [_remap_name(item, name_map) for item in val]

    if "escort" in remapped and isinstance(remapped["escort"], str):
        remapped["escort"] = _remap_name(remapped["escort"], name_map)

    for field in _PAIR_LIST_FIELDS:
        val = remapped.get(field)
        if isinstance(val, list):
            remapped[field] = [
                [_remap_name(pair[0], name_map), _remap_name(pair[1], name_map)]
                if isinstance(pair, (list, tuple)) and len(pair) == 2
                else copy.deepcopy(pair)
                for pair in val
            ]

    for field in _ENTITY_DICT_FIELDS:
        val = remapped.get(field)
        if isinstance(val, dict):
            remapped[field] = {_remap_name(k, name_map): v for k, v in val.items()}

    if isinstance(remapped.get("clauses"), list):
        remapped["clauses"] = [_remap_clause(c, name_map) for c in remapped["clauses"]]

    return remapped
