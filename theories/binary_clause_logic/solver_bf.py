"""
Brute-force truth-table solver for binary_clause_logic.

Independent second solver for verifier consensus. Enumerates all 2^n assignments
and checks each against all clauses. No TheoryBase subclass defined here.
"""

from __future__ import annotations

BF_CAP = 15  # 2^15 = 32768 assignments; above this, inconclusive


def _validate_literal(lit: object, prop_set: set[str], label: str) -> None:
    if not isinstance(lit, dict):
        raise ValueError(f"solve_bf: {label} must be a dict, got {type(lit).__name__}")
    if "var" not in lit or "negated" not in lit:
        raise ValueError(f"solve_bf: {label} missing 'var' or 'negated'")
    var = lit["var"]
    if not isinstance(var, str) or len(var) == 0 or var.startswith("\u00ac"):
        raise ValueError(f"solve_bf: {label} 'var' must be a valid proposition str")
    if var not in prop_set:
        raise ValueError(f"solve_bf: {label} var {var!r} not in propositions")
    if not isinstance(lit["negated"], bool):
        raise ValueError(f"solve_bf: {label} 'negated' must be a bool")


def _validate_clause(clause: object, idx: int, prop_set: set[str]) -> None:
    if not isinstance(clause, dict):
        raise ValueError(f"solve_bf: clause[{idx}] must be a dict")
    ctype = clause.get("type")
    if ctype == "disjunction":
        lits = clause.get("literals")
        if not isinstance(lits, list) or len(lits) != 2:
            raise ValueError(f"solve_bf: clause[{idx}] disjunction 'literals' must have length 2")
        _validate_literal(lits[0], prop_set, f"clause[{idx}].literals[0]")
        _validate_literal(lits[1], prop_set, f"clause[{idx}].literals[1]")
        return
    if ctype == "implication":
        _validate_literal(clause.get("ante"), prop_set, f"clause[{idx}].ante")
        _validate_literal(clause.get("cons"), prop_set, f"clause[{idx}].cons")
        return
    if ctype == "assertion":
        _validate_literal(clause.get("lit"), prop_set, f"clause[{idx}].lit")
        return
    raise ValueError(f"solve_bf: clause[{idx}] unknown clause type {ctype!r}")


def _validate_spec(spec: dict) -> None:
    if not isinstance(spec, dict):
        raise ValueError(f"solve_bf: spec must be a dict, got {type(spec).__name__}")
    for key in ("propositions", "clauses"):
        if key not in spec:
            raise KeyError(f"solve_bf: spec missing required key '{key}'")

    propositions = spec["propositions"]
    if not isinstance(propositions, list) or len(propositions) == 0:
        raise ValueError("solve_bf: 'propositions' must be a non-empty list")
    for p in propositions:
        if not isinstance(p, str) or len(p) == 0 or p.startswith("\u00ac"):
            raise ValueError("solve_bf: every proposition must be a valid non-empty str")
    prop_set = set(propositions)
    if len(prop_set) != len(propositions):
        raise ValueError("solve_bf: 'propositions' contains duplicates")

    clauses = spec["clauses"]
    if not isinstance(clauses, list):
        raise ValueError("solve_bf: 'clauses' must be a list")
    for idx, clause in enumerate(clauses):
        _validate_clause(clause, idx, prop_set)


def _eval_literal(lit: dict, assignment: dict) -> bool:
    return assignment[lit["var"]] != lit["negated"]


def _eval_all_clauses(clauses: list, assignment: dict) -> bool:
    for clause in clauses:
        t = clause["type"]
        if t == "disjunction":
            if not any(_eval_literal(lit, assignment) for lit in clause["literals"]):
                return False
        elif t == "implication":
            if not (not _eval_literal(clause["ante"], assignment) or _eval_literal(clause["cons"], assignment)):
                return False
        elif t == "assertion":
            if not _eval_literal(clause["lit"], assignment):
                return False
        else:
            raise ValueError(f"unknown clause type {t!r}")
    return True


def solve_bf(spec: dict) -> tuple[bool, dict | None] | None:
    """
    Returns (True, assignment) on SAT, (False, None) on UNSAT, None when n > BF_CAP (inconclusive).
    """
    _validate_spec(spec)
    propositions = spec["propositions"]
    n = len(propositions)
    if n > BF_CAP:
        return None
    clauses = spec["clauses"]
    for bits in range(2 ** n):
        assignment = {propositions[i]: bool((bits >> i) & 1) for i in range(n)}
        if _eval_all_clauses(clauses, assignment):
            return (True, assignment)
    return (False, None)
