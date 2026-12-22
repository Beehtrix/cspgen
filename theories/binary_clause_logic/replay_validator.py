from __future__ import annotations


def _valid_literal(lit: object, prop_set: set[str]) -> bool:
    if not isinstance(lit, dict):
        return False
    var = lit.get("var")
    negated = lit.get("negated")
    if not isinstance(var, str) or len(var) == 0 or var.startswith("\u00ac"):
        return False
    if var not in prop_set:
        return False
    return isinstance(negated, bool)


def _valid_clause(clause: object, prop_set: set[str]) -> bool:
    if not isinstance(clause, dict):
        return False
    ctype = clause.get("type")
    if ctype == "assertion":
        return _valid_literal(clause.get("lit"), prop_set)
    if ctype == "implication":
        return _valid_literal(clause.get("ante"), prop_set) and _valid_literal(
            clause.get("cons"), prop_set
        )
    if ctype == "disjunction":
        lits = clause.get("literals")
        if not isinstance(lits, list) or len(lits) != 2:
            return False
        return _valid_literal(lits[0], prop_set) and _valid_literal(lits[1], prop_set)
    return False


def _extract_valid_spec(spec: object) -> tuple[set[str], list[dict]] | None:
    if not isinstance(spec, dict):
        return None
    propositions = spec.get("propositions")
    if not isinstance(propositions, list) or len(propositions) == 0:
        return None
    for p in propositions:
        if not isinstance(p, str) or len(p) == 0 or p.startswith("\u00ac"):
            return None
    prop_set = set(propositions)
    if len(prop_set) != len(propositions):
        return None

    clauses = spec.get("clauses")
    if not isinstance(clauses, list) or len(clauses) == 0:
        return None
    for clause in clauses:
        if not _valid_clause(clause, prop_set):
            return None
    return prop_set, clauses


def _eval_literal(lit: dict, assignment: dict[str, bool]) -> bool:
    return assignment[lit["var"]] != lit["negated"]


def _clause_satisfied(clause: dict, assignment: dict[str, bool]) -> bool:
    clause_type = clause["type"]
    if clause_type == "assertion":
        return _eval_literal(clause["lit"], assignment)
    if clause_type == "implication":
        return (not _eval_literal(clause["ante"], assignment)) or _eval_literal(
            clause["cons"], assignment
        )
    if clause_type == "disjunction":
        return any(_eval_literal(lit, assignment) for lit in clause["literals"])
    raise ValueError(f"unknown clause type: {clause_type!r}")


def replay_validator(spec: dict, model: dict) -> bool:
    parsed = _extract_valid_spec(spec)
    if parsed is None:
        return False
    prop_set, clauses = parsed

    if not isinstance(model, dict):
        return False
    assignment = model.get("Model")
    if not isinstance(assignment, dict):
        return False

    if prop_set != set(assignment.keys()):
        return False

    if not all(isinstance(v, bool) for v in assignment.values()):
        return False

    for clause in clauses:
        if not _clause_satisfied(clause, assignment):
            return False

    return True
