"""Deterministic L0-L2 prose renderer for pair_exclusion (T1.2a)."""

from __future__ import annotations

from prose.prose_params import ProseParameters, UnsupportedParameterCombinationError
from prose.renderers._ordering import canonical_seed, crc32_index, crc32_permute
from theories.pair_exclusion.valid_state import validate_semantics

POOLS: dict[int, list[str]] = {
    0: [
        "{u} and {v} may not be left alone together.",
        "Leaving {u} alone with {v} is not allowed.",
        "{u} and {v} must be kept apart when unsupervised.",
    ],
    1: [
        "{u} and {v} become dangerous to one another when unattended.",
        "{u} and {v} grow hostile toward one another without supervision.",
        "{u} becomes dangerous in the presence of {v} without supervision.",
        "{u} threatens the safety of {v} whenever supervision is absent.",
        "Leaving {u} alongside {v} unguarded creates immediate danger.",
        "Without supervision, {u} and {v} clash dangerously.",
    ],
    2: [
        "{u} is never left unsupervised in the presence of {v}.",
        "{u} is unable to remain unattended alongside {v}.",
        "{u} is not permitted alongside {v} unless supervised.",
        "No safe state keeps {u} and {v} unattended together.",
        "Leaving {u} alone with {v} fails to keep them safe.",
        "Unattended contact between {u} and {v} is excluded at all locations.",
    ],
}

CAPACITY_POOLS: dict[int, list[str]] = {
    1: [
        ", taking at most {capacity} of them on each crossing.",
        ", with space for up to {capacity} of them per trip.",
        ", carrying at most {capacity} of them at a time.",
    ],
    2: [
        ", never taking more than {capacity} of them on a single passage.",
        ", unable to carry more than {capacity} of them in one crossing.",
        ", never carrying more than {capacity} of them on any single passage.",
    ],
}


def render(
    spec: dict,
    params: ProseParameters,
    name_map: dict[str, str],
    theme_data: dict | None = None,
) -> str:
    """Render a pair_exclusion spec deterministically at distribution_level 0..2."""
    validate_semantics(spec)
    level = params.distribution_level
    if level not in POOLS:
        raise UnsupportedParameterCombinationError(
            f"No sentence pool for theory='pair_exclusion', "
            f"distribution_level={level}."
        )
    if "predation" not in spec:
        raise ValueError("render_deterministic: spec is missing required field 'predation'")
    pairs = spec["predation"]
    if not pairs:
        raise ValueError("render_deterministic: spec['predation'] is empty - no sentences to render")

    escort_raw = spec.get("escort", "")
    escort_name = name_map.get(escort_raw, escort_raw)
    capacity = spec.get("capacity", 1)
    objects = spec.get("objects", [])
    passengers = [name_map.get(o, o) for o in objects if o != escort_raw]
    transport_noun = (theme_data or {}).get("transport_noun", "")
    vessel_phrase = f" using the {transport_noun.lower()}" if transport_noun else ""
    latent_bounds: dict[str, str] = (theme_data or {}).get("latent_bounds") or {}
    latent_entity_set = bool((theme_data or {}).get("latent_entity_set"))

    seed_parts = [
        *[f"obj:{o}" for o in objects],
        f"escort:{escort_raw}",
        *[f"pred:{a}:{b}" for a, b in pairs],
    ]
    if "capacity" not in latent_bounds:
        seed_parts.append(f"cap:{capacity}")
    seed = canonical_seed("pair_exclusion", seed_parts)

    if "capacity" in latent_bounds:
        cap_clause = f", and can carry up to {latent_bounds['capacity']} at a time."
    elif level in CAPACITY_POOLS:
        cap_pool = CAPACITY_POOLS[level]
        cap_clause = cap_pool[crc32_index(f"{seed}:cap", len(cap_pool))].format(
            capacity=capacity
        )
    else:
        cap_clause = f", and can carry at most {capacity} of them at a time."
    if latent_entity_set:
        preamble = (
            f"{escort_name} may transport active items selected from {', '.join(passengers)}"
            f"{vessel_phrase}{cap_clause}"
        )
    else:
        preamble = (
            f"{escort_name} is transporting {', '.join(passengers)}{vessel_phrase}"
            f"{cap_clause}"
        )

    pool = POOLS[level]
    ordered_pairs = crc32_permute(pairs, seed, lambda p: f"{p[0]}:{p[1]}")
    sentences = [preamble]
    for raw_u, raw_v in ordered_pairs:
        template = pool[crc32_index(f"{raw_u}:{raw_v}", len(pool))]
        u = name_map.get(raw_u, raw_u)
        v = name_map.get(raw_v, raw_v)
        sentences.append(template.format(u=u, v=v))

    return " ".join(sentences)
