"""Deterministic L0-L2 prose renderer for binary_clause_logic (T3.1)."""

from __future__ import annotations

from prose.prose_params import ProseParameters, UnsupportedParameterCombinationError
from prose.renderers._ordering import canonical_seed, crc32_index, crc32_permute

POOLS: dict[str, dict[int, list[str]]] = {
    "assertion": {
        0: [
            "It is established that {lit}.",
            "In every valid assignment, {lit}.",
            "It is guaranteed that {lit}.",
        ],
        1: [
            "In every valid state, {lit}.",
            "The system operates under the condition that {lit}.",
            "Current evidence confirms that {lit}.",
            "Observation verifies that {lit}.",
            "Every admissible configuration ensures that {lit}.",
        ],
        2: [
            "It is never the case that {opp_lit}.",
            "No valid configuration permits a state where {opp_lit}.",
            "A configuration fails to remain valid whenever {opp_lit}.",
            "A state is ruled out whenever {opp_lit}.",
            "No assignment remains valid if {opp_lit}.",
        ],
    },
    "implication": {
        0: [
            "If {ante}, then {cons}.",
            "Whenever {ante}, {cons}.",
            "Provided that {ante}, {cons}.",
        ],
        1: [
            "Observing that {ante} indicates that {cons}.",
            "Once {ante}, the state ensures that {cons}.",
            "Under the condition that {ante}, {cons}.",
            "Whenever {ante}, the configuration ensures that {cons}.",
            "Seeing that {ante} guarantees that {cons}.",
        ],
        2: [
            "It is never true that {ante} while {opp_cons}.",
            "No valid state allows a condition where {ante} and {opp_cons}.",
            "A state is invalid whenever {ante} while {opp_cons}.",
            "When {ante}, failing to ensure that {cons} leaves the state invalid.",
            "Validity breaks in any state where {ante} and {opp_cons}.",
        ],
    },
    "disjunction": {
        0: [
            "At least one of the following holds: {left}, or {right}.",
            "Either {left}, or {right}.",
            "It must be the case that {left} or {right}.",
        ],
        1: [
            "Every valid configuration ensures that {left} or that {right}.",
            "The system ensures that either {left} or {right}.",
            "At least one of the following takes effect: {left}, or {right}.",
            "In valid operation, either {left} or {right}.",
            "In every valid state, at least one of the following holds: {left}, or {right}.",
        ],
        2: [
            "It is never the case that {opp_left} and {opp_right} simultaneously.",
            "No valid configuration permits a state where {opp_left} and {opp_right}.",
            "A state fails to satisfy the rules whenever {opp_left} and {opp_right}.",
            "No assignment remains valid if {opp_left} while {opp_right}.",
            "Unless {left} or {right}, validity fails.",
        ],
    },
}


def _format_literal(
    var: str,
    negated: bool,
    name_map: dict[str, str],
    level: int,
) -> str:
    """Format a literal at distribution level 0, 1, or 2."""
    disp = name_map.get(var, var)
    if level == 0:
        return f"{disp} is false" if negated else f"{disp} is true"
    if level == 1:
        return f"{disp} is inactive" if negated else f"{disp} is active"
    return f"{disp} is absent" if negated else f"{disp} holds"


def _validate_literal(
    lit: object,
    prop_set: set[str],
    label: str,
) -> tuple[str, bool]:
    """Validate a clause literal dict and return (var, negated)."""
    if not isinstance(lit, dict) or "var" not in lit or "negated" not in lit:
        raise ValueError(f"render_deterministic: {label} missing 'var' or 'negated'")
    var = lit["var"]
    if not isinstance(var, str) or var not in prop_set:
        raise ValueError(
            f"render_deterministic: {label} 'var' {var!r} is not in propositions"
        )
    negated = lit["negated"]
    if not isinstance(negated, bool):
        raise ValueError(f"render_deterministic: {label} 'negated' must be a bool")
    return var, negated


def _validate_and_key_clause(clause: object, prop_set: set[str]) -> str:
    """Validate a 2-SAT clause dict and return its canonical CRC32 key."""
    if not isinstance(clause, dict):
        raise ValueError("render_deterministic: every clause must be a dict")
    ctype = clause.get("type")
    if ctype == "assertion":
        var, negated = _validate_literal(clause.get("lit"), prop_set, "assertion 'lit'")
        return f"assertion:{var}:{int(negated)}"
    if ctype == "implication":
        ante_var, ante_neg = _validate_literal(
            clause.get("ante"), prop_set, "implication 'ante'"
        )
        cons_var, cons_neg = _validate_literal(
            clause.get("cons"), prop_set, "implication 'cons'"
        )
        return f"implication:{ante_var}:{int(ante_neg)}:{cons_var}:{int(cons_neg)}"
    if ctype == "disjunction":
        lits = clause.get("literals")
        if not isinstance(lits, list) or len(lits) != 2:
            raise ValueError(
                "render_deterministic: disjunction 'literals' must be a list of length 2"
            )
        v0, n0 = _validate_literal(lits[0], prop_set, "disjunction literals[0]")
        v1, n1 = _validate_literal(lits[1], prop_set, "disjunction literals[1]")
        return f"disjunction:{v0}:{int(n0)}:{v1}:{int(n1)}"
    raise ValueError(f"render_deterministic: unknown clause type {ctype!r}")


def _render_clause(
    clause: dict,
    key: str,
    name_map: dict[str, str],
    level: int,
) -> str:
    """Render a pre-validated 2-SAT clause deterministically."""
    ctype = clause["type"]
    pool = POOLS[ctype][level]
    template = pool[crc32_index(key, len(pool))]
    if ctype == "assertion":
        lit = clause["lit"]
        var, negated = lit["var"], lit["negated"]
        return template.format(
            lit=_format_literal(var, negated, name_map, level),
            opp_lit=_format_literal(var, not negated, name_map, level),
        )
    if ctype == "implication":
        ante, cons = clause["ante"], clause["cons"]
        return template.format(
            ante=_format_literal(ante["var"], ante["negated"], name_map, level),
            cons=_format_literal(cons["var"], cons["negated"], name_map, level),
            opp_cons=_format_literal(cons["var"], not cons["negated"], name_map, level),
        )
    l0, l1 = clause["literals"]
    return template.format(
        left=_format_literal(l0["var"], l0["negated"], name_map, level),
        right=_format_literal(l1["var"], l1["negated"], name_map, level),
        opp_left=_format_literal(l0["var"], not l0["negated"], name_map, level),
        opp_right=_format_literal(l1["var"], not l1["negated"], name_map, level),
    )


def _validate_render_spec(spec: dict) -> tuple[list[str], set[str], list]:
    """Validate top-level propositions and clauses for deterministic rendering."""
    if not isinstance(spec, dict):
        raise ValueError("render_deterministic: spec must be a dict")
    for key in ("propositions", "clauses"):
        if key not in spec:
            raise ValueError(
                f"render_deterministic: spec is missing required field '{key}'"
            )
    propositions = spec["propositions"]
    if not isinstance(propositions, list) or not propositions:
        raise ValueError(
            "render_deterministic: spec['propositions'] must be a non-empty list"
        )
    for prop in propositions:
        if not isinstance(prop, str) or not prop or prop.startswith("\u00ac"):
            raise ValueError(
                "render_deterministic: every proposition must be a non-empty string"
            )
    prop_set = set(propositions)
    if len(prop_set) != len(propositions):
        raise ValueError("render_deterministic: spec['propositions'] must be unique")
    clauses = spec["clauses"]
    if not isinstance(clauses, list) or not clauses:
        raise ValueError(
            "render_deterministic: spec['clauses'] must be a non-empty list"
        )
    return propositions, prop_set, clauses


def render(
    spec: dict,
    params: ProseParameters,
    name_map: dict[str, str],
    theme_data: dict | None = None,
) -> str:
    """Render a binary_clause_logic spec deterministically at distribution_level 0..2."""
    del theme_data
    level = params.distribution_level
    if level not in (0, 1, 2):
        raise UnsupportedParameterCombinationError(
            f"No sentence pool for theory='binary_clause_logic', "
            f"distribution_level={level}."
        )
    propositions, prop_set, clauses = _validate_render_spec(spec)
    keyed_clauses = [
        (clause, _validate_and_key_clause(clause, prop_set)) for clause in clauses
    ]
    seed = canonical_seed(
        "binary_clause_logic",
        [
            *[f"p:{prop}" for prop in propositions],
            *[f"c:{key}" for _, key in keyed_clauses],
        ],
    )
    display_names = [name_map.get(str(prop), str(prop)) for prop in propositions]
    if len(display_names) == 1:
        names_text = display_names[0]
    elif len(display_names) == 2:
        names_text = f"{display_names[0]} and {display_names[1]}"
    else:
        names_text = f"{', '.join(display_names[:-1])}, and {display_names[-1]}"
    sentences = [
        f"The tracked propositions are {names_text}, each taking a truth value."
    ]
    for clause, key in crc32_permute(keyed_clauses, seed, lambda item: item[1]):
        sentences.append(_render_clause(clause, key, name_map, level))
    return " ".join(sentences)
