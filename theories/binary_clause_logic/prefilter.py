"""
TC1 unit-propagation prefilter for binary_clause_logic.

Responsibilities:
  - prefilter: validate spec integrity and catch O(|clauses|) unit-assertion
    contradictions before the Tarjan SCC solver is invoked.
"""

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


def prefilter(spec: dict) -> bool:
    """
    Returns True iff the spec passes TC1 structural checks.

    TC1: if the same variable appears in two assertion clauses with opposite
    polarities, the formula is immediately UNSAT without building H.

    Called on SAT candidates only. The Tarjan SCC solver handles all structural
    UNSAT from binary-clause cycles that TC1 does not catch.
    """
    if not isinstance(spec, dict):
        return False

    propositions = spec.get("propositions")
    if not isinstance(propositions, list) or len(propositions) == 0:
        return False
    for p in propositions:
        if not isinstance(p, str) or len(p) == 0 or p.startswith("\u00ac"):
            return False
    prop_set = set(propositions)
    if len(prop_set) != len(propositions):
        return False

    clauses = spec.get("clauses")
    if not isinstance(clauses, list) or len(clauses) == 0:
        return False

    seen: dict[str, set[bool]] = {}
    for clause in clauses:
        if not _valid_clause(clause, prop_set):
            return False
        if clause["type"] != "assertion":
            continue
        lit = clause["lit"]
        var = lit["var"]
        negated = lit["negated"]
        polarities = seen.setdefault(var, set())
        polarities.add(negated)
        if len(polarities) == 2:
            return False

    return True
