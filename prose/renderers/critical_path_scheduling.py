"""Deterministic L0-L2 prose renderer for critical_path_scheduling (T2.2a)."""

from __future__ import annotations

from prose.prose_params import ProseParameters, UnsupportedParameterCombinationError
from prose.renderers._ordering import canonical_seed, crc32_index, crc32_permute
from theories.critical_path_scheduling.valid_state import validate_semantics

POOLS: dict[int, list[str]] = {
    0: [
        "{a} must finish before {b} can start.",
        "{a} must be completed before {b} begins.",
        "{b} starts only after {a} has finished.",
    ],
    1: [
        "{a} unlocks the start of {b}.",
        "{a} prepares the handoff that {b} depends on.",
        "{b} awaits the completion of {a}.",
        "{b} launches only once {a} wraps up.",
        "Finishing {a} releases {b} to run.",
        "Completing {a} satisfies the prerequisite for {b}.",
    ],
    2: [
        "{b} fails to start while {a} remains unfinished.",
        "{b} is unable to begin until {a} is no longer incomplete.",
        "{b} is not cleared to run while {a} stays incomplete.",
        "Starting {b} remains blocked until {a} has finished.",
        "{b} remains idle as long as {a} has not finished.",
        "Unless {a} has already concluded, {b} does not start.",
    ],
}

DEADLINE_POOLS: dict[int, list[str]] = {
    1: [
        "and every task must finish within {deadline} {time_unit} total.",
        "requiring all work to wrap up within {deadline} {time_unit}.",
        "with all tasks concluding no later than {deadline} {time_unit} elapsed.",
    ],
    2: [
        "and no task is permitted to finish later than {deadline} {time_unit} total.",
        "failing to stay valid if total elapsed time exceeds {deadline} {time_unit}.",
        "leaving no task still running past {deadline} {time_unit} total.",
    ],
}


def render(
    spec: dict,
    params: ProseParameters,
    name_map: dict[str, str],
    theme_data: dict | None = None,
) -> str:
    """Render a critical_path_scheduling spec deterministically at distribution_level 0..2."""
    validate_semantics(spec)
    level = params.distribution_level
    if level not in POOLS:
        raise UnsupportedParameterCombinationError(
            f"No sentence pool for theory='critical_path_scheduling', "
            f"distribution_level={level}."
        )
    for key in ("entities", "durations", "deadline", "dependencies"):
        if key not in spec:
            raise ValueError(f"render_deterministic: spec is missing required field '{key}'")

    entities = spec["entities"]
    if not isinstance(entities, list) or not entities:
        raise ValueError("render_deterministic: spec['entities'] must be a non-empty list")

    durations = spec["durations"]
    deadline = spec["deadline"]
    pairs = spec["dependencies"]
    latent_bounds: dict[str, str] = (theme_data or {}).get("latent_bounds") or {}
    latent_entity_set = bool((theme_data or {}).get("latent_entity_set"))

    seed_parts = [
        *[f"ent:{ent}" for ent in entities],
        *[f"dur:{ent}:{durations[ent]}" for ent in entities],
        *[f"dep:{a}:{b}" for a, b in pairs],
    ]
    if "deadline" not in latent_bounds:
        seed_parts.append(f"deadline:{deadline}")
    seed = canonical_seed("critical_path_scheduling", seed_parts)

    display_names = [name_map.get(str(ent), str(ent)) for ent in entities]
    intro_sentence = (
        f"The candidate schedule lists tasks {', '.join(display_names)}."
        if latent_entity_set
        else f"The schedule covers tasks {', '.join(display_names)}."
    )
    sentences = [intro_sentence]
    for ent in entities:
        disp = name_map.get(str(ent), str(ent))
        dur = durations[ent]
        dur_unit = "time unit" if dur == 1 else "time units"
        sentences.append(f"{disp} takes {dur} {dur_unit}.")

    deadline_unit = "time unit" if deadline == 1 else "time units"
    if "deadline" in latent_bounds:
        task_subj = "every active task" if latent_entity_set else "every task"
        deadline_clause = f"and {task_subj} must finish within {latent_bounds['deadline']}."
    elif latent_entity_set:
        deadline_clause = (
            f"and every active task must finish within {deadline} {deadline_unit} total."
        )
    elif level in DEADLINE_POOLS:
        d_pool = DEADLINE_POOLS[level]
        deadline_clause = d_pool[crc32_index(f"{seed}:deadline", len(d_pool))].format(
            deadline=deadline, time_unit=deadline_unit
        )
    else:
        deadline_clause = (
            f"and every task must finish within {deadline} {deadline_unit} total."
        )
    sentences.append(
        "Tasks with no ordering dependency between them may run concurrently, "
        f"{deadline_clause}"
    )

    pool = POOLS[level]
    for raw_a, raw_b in crc32_permute(pairs, seed, lambda p: f"{p[0]}:{p[1]}"):
        template = pool[crc32_index(f"{raw_a}:{raw_b}", len(pool))]
        a = name_map.get(raw_a, raw_a)
        b = name_map.get(raw_b, raw_b)
        sentences.append(template.format(a=a, b=b))

    return " ".join(sentences)
