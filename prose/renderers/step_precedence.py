"""Deterministic L0-L2 prose renderer for step_precedence (T2.1)."""

from __future__ import annotations

from prose.prose_params import ProseParameters, UnsupportedParameterCombinationError
from prose.renderers._ordering import canonical_seed, crc32_index, crc32_permute
from theories.step_precedence.valid_state import validate_semantics

POOLS: dict[int, list[str]] = {
    0: [
        "{a} must complete before {b} can begin.",
        "{a} must be finished before {b} starts.",
        "{a} is required before {b}.",
    ],
    1: [
        "{a} unlocks the path for {b}.",
        "{a} furnishes the foundation on which {b} proceeds.",
        "{a} supplies what {b} consumes.",
        "{a} paves the way for {b} to follow.",
        "{b} waits until {a} has wrapped up.",
        "Only after {a} clears does {b} move forward.",
    ],
    2: [
        "{b} is unable to commence while {a} remains unfinished.",
        "{b} remains unavailable until {a} finishes.",
        "{b} fails to proceed in a state where {a} is outstanding.",
        "Starting {b} is not permitted before {a} concludes.",
        "While {a} remains pending, {b} stays blocked.",
        "{b} remains held back as long as {a} stays unfinished.",
    ],
}


def render(
    spec: dict,
    params: ProseParameters,
    name_map: dict[str, str],
    theme_data: dict | None = None,
) -> str:
    """Render a step_precedence spec deterministically at distribution_level 0..2."""
    latent_entity_set = bool((theme_data or {}).get("latent_entity_set"))
    validate_semantics(spec)
    if params.distribution_level not in POOLS:
        raise UnsupportedParameterCombinationError(
            f"No sentence pool for theory='step_precedence', "
            f"distribution_level={params.distribution_level}."
        )
    if "dependencies" not in spec:
        raise ValueError("render_deterministic: spec is missing required field 'dependencies'")
    pairs = spec["dependencies"]
    entities = spec.get("entities") or []
    if not pairs and not entities:
        raise ValueError("render_deterministic: spec['dependencies'] is empty - no sentences to render")

    seed = canonical_seed(
        "step_precedence",
        [
            *[f"ent:{ent}" for ent in entities],
            *[f"dep:{a}:{b}" for a, b in pairs],
        ],
    )
    pool = POOLS[params.distribution_level]
    sentences: list[str] = []
    if entities:
        names = [name_map.get(str(ent), str(ent)) for ent in entities]
        intro = (
            f"The candidate tasks to filter and order are {', '.join(names)}."
            if latent_entity_set
            else f"The tasks to order are {', '.join(names)}."
        )
        sentences.append(intro)
    for raw_a, raw_b in crc32_permute(pairs, seed, lambda p: f"{p[0]}:{p[1]}"):
        template = pool[crc32_index(f"{raw_a}:{raw_b}", len(pool))]
        a = name_map.get(raw_a, raw_a)
        b = name_map.get(raw_b, raw_b)
        sentences.append(template.format(a=a, b=b))

    return " ".join(sentences)
