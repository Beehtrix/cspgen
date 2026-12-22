"""
Pydantic v2 models for binary_clause_logic puzzle specs (T3.1).

Three model classes:
  BinaryClauseLogicUnitResult     -- bare solver output for MacroDAG formal_records
  BinaryClauseLogicSpec           -- minimal authoring input
  CertifiedBinaryClauseLogicSpec  -- enriched output from solver.py and the catalog pipeline

Use model_json_schema() to regenerate schemas/binary_clause_logic/*.json.
"""

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    model_validator,
)

# ---------------------------------------------------------------------------
# Valid clause types & pure validation helpers
# ---------------------------------------------------------------------------

_VALID_CLAUSE_TYPES = {"implication", "disjunction", "assertion"}


def _validate_authoring_literal(lit: object, prop_set: set[str], label: str) -> None:
    if not isinstance(lit, dict):
        raise ValueError(f"{label} must be a dict; got {type(lit).__name__!r}")
    if "var" not in lit or lit["var"] is None:
        raise ValueError(f"{label} is missing 'var' key")
    var = lit["var"]
    if not isinstance(var, str) or len(var) == 0 or var.startswith("\u00ac"):
        raise ValueError(f"{label}.var must be a valid non-empty str; got {var!r}")
    if var not in prop_set:
        raise ValueError(f"{label}.var = {var!r} not in propositions")
    if "negated" not in lit:
        raise ValueError(f"{label} is missing 'negated' key")
    if type(lit["negated"]) is not bool:
        raise ValueError(f"{label}.negated must be a bool; got {lit['negated']!r}")


def _validate_authoring_clause(clause: object, idx: int, prop_set: set[str]) -> None:
    if not isinstance(clause, dict):
        raise ValueError(f"clause[{idx}] must be a dict; got {type(clause).__name__!r}")
    if "type" not in clause:
        raise ValueError(f"clause[{idx}] is missing required 'type' key")
    clause_type = clause["type"]
    if clause_type not in _VALID_CLAUSE_TYPES:
        raise ValueError(
            f"clause[{idx}] has invalid type {clause_type!r}; "
            f"must be one of {sorted(_VALID_CLAUSE_TYPES)}"
        )

    if clause_type == "implication":
        for role in ("ante", "cons"):
            if role not in clause:
                raise ValueError(f"clause[{idx}] (implication) is missing '{role}' key")
            _validate_authoring_literal(
                clause[role], prop_set, f"clause[{idx}] (implication) '{role}'"
            )
        return

    if clause_type == "disjunction":
        if "literals" not in clause:
            raise ValueError(f"clause[{idx}] (disjunction) is missing 'literals' key")
        literals = clause["literals"]
        if not isinstance(literals, list) or len(literals) != 2:
            raise ValueError(
                f"clause[{idx}] (disjunction) 'literals' must have exactly 2 entries; "
                f"got {len(literals) if isinstance(literals, list) else type(literals).__name__}"
            )
        for j, lit in enumerate(literals):
            _validate_authoring_literal(
                lit, prop_set, f"clause[{idx}] (disjunction) literals[{j}]"
            )
        return

    if "lit" not in clause:
        raise ValueError(f"clause[{idx}] (assertion) is missing 'lit' key")
    _validate_authoring_literal(
        clause["lit"], prop_set, f"clause[{idx}] (assertion) 'lit'"
    )


def _eval_literal(lit: dict, assignment: dict[str, bool]) -> bool:
    return assignment[lit["var"]] != lit["negated"]


def _clause_satisfied(clause: dict, assignment: dict[str, bool]) -> bool:
    ctype = clause["type"]
    if ctype == "assertion":
        return _eval_literal(clause["lit"], assignment)
    if ctype == "implication":
        return (not _eval_literal(clause["ante"], assignment)) or _eval_literal(
            clause["cons"], assignment
        )
    return any(_eval_literal(lit, assignment) for lit in clause["literals"])


# ---------------------------------------------------------------------------
# Core models
# ---------------------------------------------------------------------------


class BinaryClauseLogicUnitResult(BaseModel):
    """Bare solver output -- what MacroDAG formal_records contain for binary_clause_logic units."""

    model_config = ConfigDict(extra="forbid")

    Model: dict[str, StrictBool] | None = None
    true_count: StrictInt | None = Field(default=None, ge=0)
    uniqueness_by: str | None = None
    contradiction_var: str | None = None
    contradiction_scc: list[str] | None = None
    unsat_reason: str | None = None
    sat_certificate: dict | None = None
    unsat_certificate: dict | None = None

    @model_validator(mode="after")
    def _check_modality(self) -> "BinaryClauseLogicUnitResult":
        if (self.sat_certificate is None) == (self.unsat_certificate is None):
            raise ValueError(
                "exactly one of sat_certificate/unsat_certificate must be non-null"
            )
        return self


class BinaryClauseLogicSpec(BaseModel):
    """Minimal authoring spec. Propositions and clauses over those propositions."""

    model_config = ConfigDict(extra="allow")

    theory: Literal["binary_clause_logic"] = "binary_clause_logic"
    propositions: list[str] = Field(min_length=1, description="All proposition names. Must be unique.")
    clauses: list[dict] = Field(min_length=1, description="Clauses over the propositions.")

    @model_validator(mode="after")
    def _check_authoring_invariants(self) -> "BinaryClauseLogicSpec":
        for idx, prop in enumerate(self.propositions):
            if len(prop) == 0 or prop.startswith("\u00ac"):
                raise ValueError(
                    f"propositions[{idx}] must be a valid non-empty str without leading negation; got {prop!r}"
                )

        prop_set = set(self.propositions)
        if len(self.propositions) != len(prop_set):
            seen: set[str] = set()
            duplicates: set[str] = set()
            for x in self.propositions:
                if x in seen:
                    duplicates.add(x)
                else:
                    seen.add(x)
            raise ValueError(
                f"propositions must be unique; duplicates: {sorted(duplicates, key=str)}"
            )

        for i, clause in enumerate(self.clauses):
            _validate_authoring_clause(clause, i, prop_set)

        return self


class CertifiedBinaryClauseLogicSpec(BinaryClauseLogicSpec):
    """
    Enriched spec written by solver.py and the catalog pipeline.
    Inherits all BinaryClauseLogicSpec fields.
    """

    model_config = ConfigDict(extra="forbid")

    # SAT fields (None on UNSAT)
    Model: dict[str, StrictBool] | None = None
    uniqueness_by: str | None = None
    true_count: StrictInt | None = Field(default=None, ge=0)

    # UNSAT fields (None on SAT)
    contradiction_var: str | None = None
    contradiction_scc: list[str] | None = None
    unsat_reason: str | None = None

    # Certificate dicts (always present in certified specs)
    sat_certificate: dict | None = None
    unsat_certificate: dict | None = None

    def _check_sat_branch(self) -> None:
        """Validate SAT branch: Model keys, clause satisfaction, certificate, and UNSAT fields absent."""
        if self.Model is None:
            return
        prop_set = set(self.propositions)

        model_keys = set(self.Model.keys())
        if model_keys != prop_set:
            extra = sorted(model_keys - prop_set, key=str)
            missing = sorted(prop_set - model_keys, key=str)
            raise ValueError(
                f"Model keys must match propositions exactly; "
                f"extra={extra or 'none'}, missing={missing or 'none'}"
            )

        for idx, clause in enumerate(self.clauses):
            if not _clause_satisfied(clause, self.Model):
                raise ValueError(f"SAT branch: Model violates clause[{idx}]")

        if self.sat_certificate is None:
            raise ValueError("SAT branch: sat_certificate must not be None when Model is not None")
        if self.sat_certificate.get("type") != "truth_assignment":
            raise ValueError("SAT branch: sat_certificate.type must be 'truth_assignment'")
        cert_assign = self.sat_certificate.get("assignment")
        if (
            not isinstance(cert_assign, dict)
            or not all(type(v) is bool for v in cert_assign.values())
            or cert_assign != self.Model
        ):
            raise ValueError("SAT branch: sat_certificate.assignment must equal Model")

        if self.true_count is None:
            raise ValueError("SAT branch: true_count must not be None when Model is not None")
        expected_true_count = sum(self.Model.values())
        if self.true_count != expected_true_count:
            raise ValueError(
                f"SAT branch: true_count={self.true_count} does not match "
                f"sum of Model values={expected_true_count}"
            )

        if self.contradiction_var is not None:
            raise ValueError("SAT branch: contradiction_var must be None when Model is not None")
        if self.contradiction_scc is not None:
            raise ValueError("SAT branch: contradiction_scc must be None when Model is not None")
        if self.unsat_reason is not None:
            raise ValueError("SAT branch: unsat_reason must be None when Model is not None")
        if self.unsat_certificate is not None:
            raise ValueError("SAT branch: unsat_certificate must be None when Model is not None")

    def _check_unsat_branch(self) -> None:
        """Validate UNSAT branch: contradiction_var in propositions, scc contents, certificate present."""
        if self.Model is not None:
            return
        prop_set = set(self.propositions)

        if self.contradiction_var is None:
            raise ValueError("UNSAT branch: contradiction_var must not be None when Model is None")
        if self.contradiction_var not in prop_set:
            raise ValueError(
                f"UNSAT branch: contradiction_var {self.contradiction_var!r} not in propositions"
            )

        if self.contradiction_scc is None or len(self.contradiction_scc) == 0:
            raise ValueError("UNSAT branch: contradiction_scc must not be None when Model is None")
        negated = "\u00ac" + self.contradiction_var
        scc_set = set(self.contradiction_scc)
        if len(scc_set) != len(self.contradiction_scc):
            raise ValueError("UNSAT branch: contradiction_scc contains duplicate entries")
        if self.contradiction_var not in scc_set:
            raise ValueError(
                f"UNSAT branch: contradiction_scc must contain {self.contradiction_var!r}"
            )
        if negated not in scc_set:
            raise ValueError(
                f"UNSAT branch: contradiction_scc must contain {negated!r}"
            )

        if self.unsat_reason is not None and self.unsat_reason != "contradiction":
            raise ValueError(
                f"UNSAT branch: unsat_reason must be 'contradiction', got {self.unsat_reason!r}"
            )

        if self.unsat_certificate is None:
            raise ValueError("UNSAT branch: unsat_certificate must not be None when Model is None")
        if self.unsat_certificate.get("type") != "contradiction":
            raise ValueError("UNSAT branch: unsat_certificate.type must be 'contradiction'")
        if self.unsat_certificate.get("var") != self.contradiction_var:
            raise ValueError("UNSAT branch: unsat_certificate.var must equal contradiction_var")
        cert_scc = self.unsat_certificate.get("scc")
        if (
            not isinstance(cert_scc, list)
            or not all(isinstance(x, str) for x in cert_scc)
            or len(set(cert_scc)) != len(cert_scc)
            or set(cert_scc) != scc_set
        ):
            raise ValueError("UNSAT branch: unsat_certificate.scc must match contradiction_scc")

        if self.sat_certificate is not None:
            raise ValueError("UNSAT branch: sat_certificate must be None when Model is None")
        if self.true_count is not None:
            raise ValueError("UNSAT branch: true_count must be None when Model is None")
        if self.uniqueness_by is not None:
            raise ValueError("UNSAT branch: uniqueness_by must be None when Model is None")

    @model_validator(mode="after")
    def _check_certified_invariants(self) -> "CertifiedBinaryClauseLogicSpec":
        self._check_sat_branch()
        self._check_unsat_branch()
        return self


# ---------------------------------------------------------------------------
# Schema generation
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse
    import json
    import sys
    from pathlib import Path

    parser = argparse.ArgumentParser(
        description="Generate JSON schemas for binary_clause_logic puzzle specs."
    )
    parser.add_argument(
        "target",
        choices=["input", "certified"],
        nargs="?",
        default="certified",
        help="Target schema: 'input' (authoring) or 'certified' (pipeline output)",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Write schema directly to schemas/binary_clause_logic/ directory",
    )
    args = parser.parse_args()

    schemas_dir = (
        Path(__file__).parent.parent.parent / "schemas" / "binary_clause_logic"
    )

    if args.target == "input":
        schema = BinaryClauseLogicSpec.model_json_schema()
        out = schemas_dir / "binary_clause_logic_spec.json"
    else:
        schema = CertifiedBinaryClauseLogicSpec.model_json_schema()
        out = schemas_dir / "certified_puzzle_spec.json"

    formatted = json.dumps(schema, indent=2, ensure_ascii=False)

    if args.write:
        schemas_dir.mkdir(parents=True, exist_ok=True)
        out.write_text(formatted + "\n", encoding="utf-8")
        print(f"Schema written to {out}", file=sys.stderr)
    else:
        print(formatted)
        print(
            f"\n# To write to disk: "
            f"python3 -m theories.binary_clause_logic.spec_models {args.target} --write",
            file=sys.stderr,
        )
