"""
Pydantic v2 models for step_precedence puzzle specs.

Two model classes:
  StepPrecedenceSpec           -- minimal authoring input
  CertifiedStepPrecedenceSpec  -- enriched output from backward_synthesizer.py and catalog pipeline

Use model_json_schema() to regenerate schemas/step_precedence/certified_puzzle_spec.json.
"""

from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    field_validator,
    model_validator,
)

from theories.step_precedence.constants import N_ORD_CAP, N_ORD_CAP_STR

# ---------------------------------------------------------------------------
# Sub-models
# ---------------------------------------------------------------------------


class StepPrecedenceSemantics(BaseModel):
    """Explicit operational semantics for step_precedence specs."""

    model_config = ConfigDict(extra="forbid")

    dependency_direction: Literal["prerequisite_before_dependent"] = Field(
        default="prerequisite_before_dependent",
        description="Each [u, v] edge in dependencies requires u to appear before v in Order.",
    )
    strict_total_order: Literal[True] = Field(
        default=True,
        description="True: Order must be a strict total permutation of all entities.",
    )

    @model_validator(mode="before")
    @classmethod
    def _reject_non_bool_flags(cls, data: Any) -> Any:
        if isinstance(data, dict) and "strict_total_order" in data:
            if not isinstance(data["strict_total_order"], bool):
                raise ValueError(
                    "strict_total_order must be boolean True, "
                    f"got {data['strict_total_order']!r}"
                )
        return data


class UnsatCertificate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["cycle"]
    cycle: list[list[str]] = Field(
        min_length=2,
        description="Directed edges [[u, v], ...] forming the closing cycle.",
    )
    proof: str = Field(description="One-line proof statement.")

    @model_validator(mode="after")
    def _check_cycle_structure(self) -> "UnsatCertificate":
        for edge in self.cycle:
            if len(edge) != 2:
                raise ValueError(
                    f"each cycle edge must be a 2-element list [u, v]; got {edge!r}"
                )
        k = len(self.cycle)
        for i in range(k):
            if self.cycle[i][1] != self.cycle[(i + 1) % k][0]:
                raise ValueError(
                    f"cycle is not continuous at position {i}: "
                    f"edge {self.cycle[i]!r} does not connect to {self.cycle[(i + 1) % k]!r}"
                )
        nodes = [edge[0] for edge in self.cycle]
        if len(nodes) != len(set(nodes)):
            raise ValueError(
                f"cycle must be simple (no repeated vertices); got {nodes}"
            )
        return self


class StepPrecedenceUnitResult(BaseModel):
    """Bare solver output - what MacroDAG formal_records contain for step_precedence units."""

    model_config = ConfigDict(extra="forbid")

    is_dag: StrictBool
    N_ord: StrictInt | str | None = None
    Order: list[str] | None = Field(default=None, min_length=1)
    longest_path_hops: StrictInt | None = Field(default=None, ge=0)
    sat_certificate: Literal["SAT"] | None = None
    unsat_certificate: UnsatCertificate | None = None

    @field_validator("N_ord", mode="before")
    @classmethod
    def _reject_bool_n_ord(cls, v: Any) -> Any:
        if isinstance(v, bool):
            raise ValueError(f"N_ord must be an integer, not bool; got {v!r}")
        return v

    def _check_sat_fields(self) -> None:
        if self.sat_certificate != "SAT":
            raise ValueError("is_dag=True but sat_certificate is not 'SAT'")
        if self.unsat_certificate is not None:
            raise ValueError("is_dag=True but unsat_certificate is not None")
        if self.N_ord is None:
            raise ValueError("is_dag=True but N_ord is None")
        if isinstance(self.N_ord, int):
            if self.N_ord < 1 or self.N_ord > N_ORD_CAP:
                raise ValueError(f"N_ord integer out of range [1, {N_ORD_CAP}]: {self.N_ord}")
        elif self.N_ord != N_ORD_CAP_STR:
            raise ValueError(f"N_ord string must be '{N_ORD_CAP_STR}'; got {self.N_ord!r}")
        if self.Order is None:
            raise ValueError("is_dag=True but Order is None")
        if len(self.Order) != len(set(self.Order)):
            raise ValueError("is_dag=True Order contains duplicate steps")
        if self.longest_path_hops is None:
            raise ValueError("is_dag=True but longest_path_hops is None")
        if self.longest_path_hops >= len(self.Order):
            raise ValueError(
                f"longest_path_hops ({self.longest_path_hops}) cannot exceed "
                f"len(Order) - 1 ({len(self.Order) - 1})"
            )

    @model_validator(mode="after")
    def _check_modality(self) -> "StepPrecedenceUnitResult":
        if self.is_dag:
            self._check_sat_fields()
            return self
        if self.sat_certificate is not None:
            raise ValueError("is_dag=False but sat_certificate is not None")
        if self.unsat_certificate is None:
            raise ValueError("is_dag=False but unsat_certificate is None")
        if self.N_ord is not None:
            raise ValueError("is_dag=False but N_ord is not None")
        if self.Order is not None:
            raise ValueError("is_dag=False but Order is not None")
        if self.longest_path_hops is not None:
            raise ValueError("is_dag=False but longest_path_hops is not None")
        return self


# ---------------------------------------------------------------------------
# Core models
# ---------------------------------------------------------------------------


class StepPrecedenceSpec(BaseModel):
    """Minimal authoring spec. Entities and dependency pairs only."""

    model_config = ConfigDict(extra="allow")

    theory: Literal["step_precedence"] = "step_precedence"
    entities: list[str] = Field(min_length=1, description="All step names. Must be unique.")
    dependencies: list[list[str]] = Field(
        default_factory=list,
        description="Ordering constraints as [[before, after], ...]. Both names must be in entities.",
    )
    semantics: StepPrecedenceSemantics = Field(
        default_factory=StepPrecedenceSemantics,
        description=(
            "Explicit operational semantics disambiguating dependency edge direction "
            "(prerequisite_before_dependent) and strict total permutation of all entities."
        ),
    )

    @model_validator(mode="after")
    def _check_authoring_invariants(self) -> "StepPrecedenceSpec":
        entity_set = set(self.entities)
        if len(self.entities) != len(entity_set):
            duplicates = {x for x in self.entities if self.entities.count(x) > 1}
            raise ValueError(f"entities must be unique; duplicates: {sorted(duplicates, key=str)}")

        dep_set: set[tuple[str, str]] = set()
        for dep in self.dependencies:
            if len(dep) != 2:
                raise ValueError(
                    f"each dependency must be a 2-element list [before, after]; got {dep!r}"
                )
            a, b = dep
            if a == b:
                raise ValueError(f"dependency [{a!r}, {b!r}] cannot link a step to itself")
            if not {a, b}.issubset(entity_set):
                missing = {a, b} - entity_set
                raise ValueError(
                    f"dependency [{a!r}, {b!r}] references {sorted(missing, key=str)!r} "
                    "which is not in entities"
                )
            if (a, b) in dep_set:
                raise ValueError(f"duplicate dependency [{a!r}, {b!r}]")
            dep_set.add((a, b))

        return self


class CertifiedStepPrecedenceSpec(StepPrecedenceSpec):
    """
    Enriched spec written by backward_synthesizer.py and the catalog pipeline.
    Inherits all StepPrecedenceSpec fields.
    """

    model_config = ConfigDict(extra="forbid")

    N_ord: StrictInt | str | None = Field(
        default=None,
        description=(
            "Number of valid topological orderings. Exact int (>= 1) when <= 10,000; "
            "the string '>10000' when the cap is exceeded. None on UNSAT instances."
        ),
    )
    Order: list[str] | None = Field(
        default=None,
        min_length=1,
        description="One valid topological ordering. Same element set as entities. None on UNSAT instances.",
    )
    longest_path_hops: StrictInt | None = Field(
        default=None,
        ge=0,
        description="Longest-path length in the dependency graph (number of edges on the longest chain). None on UNSAT instances.",
    )
    sat_certificate: Literal["SAT"] | None = None
    unsat_certificate: UnsatCertificate | None = None
    sat: StrictBool = Field(description="Outcome flag. True when a valid topological ordering exists.")
    twin_path: str | None = Field(
        default=None,
        description="Filename of the companion twin file. None for catalog entries.",
    )

    # Optional fields - present in catalog entries, absent in raw generator output
    name: str | None = Field(default=None, description="Human-readable topology name (catalog only).")
    n: StrictInt | None = Field(default=None, ge=1, description="Entity count. Equals len(entities).")
    unsat_twin: StepPrecedenceSpec | None = Field(
        default=None,
        description="The cyclic spec whose UNSAT certificate is proven (catalog only).",
    )
    solver_agreement: str | None = Field(
        default=None,
        description="Solvers that certified this entry (e.g. 'NetworkX', 'NetworkX x graphlib').",
    )

    @field_validator("N_ord", mode="before")
    @classmethod
    def _reject_bool_n_ord(cls, v: Any) -> Any:
        if isinstance(v, bool):
            raise ValueError(f"N_ord must be an integer, not bool; got {v!r}")
        return v

    @field_validator("n", mode="before")
    @classmethod
    def _reject_bool_n(cls, v: Any) -> Any:
        if isinstance(v, bool):
            raise ValueError(f"metadata 'n' must be an integer, not bool; got {v!r}")
        return v

    def _check_certificate_modality(self) -> None:
        if (self.sat_certificate is None) == (self.unsat_certificate is None):
            raise ValueError(
                "certified puzzle must have exactly one certificate: "
                "'sat_certificate' or 'unsat_certificate'"
            )
        if self.sat and self.sat_certificate is None:
            raise ValueError("sat=True but sat_certificate is None")
        if not self.sat and self.unsat_certificate is None:
            raise ValueError("sat=False but unsat_certificate is None")
        if self.sat and self.N_ord is None:
            raise ValueError("sat=True but N_ord is None")
        if self.sat and self.Order is None:
            raise ValueError("sat=True but Order is None")
        if self.sat and self.longest_path_hops is None:
            raise ValueError("sat=True but longest_path_hops is None")
        if not self.sat and self.N_ord is not None:
            raise ValueError("sat=False but N_ord is not None")
        if not self.sat and self.Order is not None:
            raise ValueError("sat=False but Order is not None")
        if not self.sat and self.longest_path_hops is not None:
            raise ValueError("sat=False but longest_path_hops is not None")

    def _check_n_ord(self) -> None:
        """Validate N_ord integer range cap and string representation."""
        if isinstance(self.N_ord, int):
            if self.N_ord < 1:
                raise ValueError(f"N_ord must be >= 1 when an integer; got {self.N_ord}")
            if self.N_ord > N_ORD_CAP:
                raise ValueError(
                    f"N_ord integer ({self.N_ord}) exceeds 10,000; must be formatted as '{N_ORD_CAP_STR}'"
                )
        elif isinstance(self.N_ord, str):
            if self.N_ord != N_ORD_CAP_STR:
                raise ValueError(f"N_ord string must be '>10000'; got {self.N_ord!r}")
        else:
            raise ValueError(
                f"N_ord must be an int or '{N_ORD_CAP_STR}', got {type(self.N_ord).__name__}: {self.N_ord!r}"
            )

    def _check_ordering_coverage(self) -> None:
        """Validate ordering covers exactly the set of declared entities."""
        if self.Order is None:
            raise ValueError("Order must not be None when _check_ordering_coverage is called")
        entity_set = set(self.entities)
        if set(self.Order) != entity_set:
            raise ValueError(
                f"ordering element set {sorted(set(self.Order), key=str)!r} "
                f"does not match entities {sorted(entity_set, key=str)!r}"
            )
        if len(self.Order) != len(self.entities):
            raise ValueError(
                f"ordering length ({len(self.Order)}) "
                f"does not match entity count ({len(self.entities)})"
            )

    def _check_ordering_dependencies(self) -> None:
        """Validate ordering respects all declared dependency constraints."""
        if self.Order is None:
            raise ValueError("Order must not be None when _check_ordering_dependencies is called")
        dep_pairs = {(a, b) for a, b in self.dependencies}
        pos = {name: i for i, name in enumerate(self.Order)}
        for a, b in dep_pairs:
            if pos[a] >= pos[b]:
                raise ValueError(
                    f"ordering violates dependency [{a!r}, {b!r}]: "
                    f"{a!r} appears at position {pos[a]}, {b!r} at {pos[b]}"
                )

    def _check_longest_path_hops(self) -> None:
        """Validate longest path hops bounds against entity and dependency counts."""
        if self.longest_path_hops is None:
            raise ValueError("longest_path_hops must not be None when _check_longest_path_hops is called")
        if self.longest_path_hops >= len(self.entities):
            raise ValueError(
                f"longest_path_hops ({self.longest_path_hops}) cannot exceed "
                f"len(entities) - 1 ({len(self.entities) - 1})"
            )
        if not self.dependencies and self.longest_path_hops != 0:
            raise ValueError("longest_path_hops must be 0 when dependencies is empty")
        if self.dependencies and self.longest_path_hops == 0:
            raise ValueError(
                "longest_path_hops must be >= 1 when dependencies is non-empty; got 0"
            )

    def _check_cycle_certificate(self) -> None:
        """Validate unsat_certificate cycle entity membership and dep containment."""
        if self.unsat_certificate is None:
            raise ValueError("unsat_certificate must not be None when _check_cycle_certificate is called")
        entity_set = set(self.entities)
        dep_pairs = {(a, b) for a, b in self.dependencies}
        cycle_edges = [tuple(e) for e in self.unsat_certificate.cycle]
        for u, v in cycle_edges:
            if not {u, v}.issubset(entity_set):
                missing = {u, v} - entity_set
                raise ValueError(
                    f"unsat_certificate cycle references {sorted(missing, key=str)!r} "
                    "which is not in entities"
                )
        # All cycle edges must be declared dependencies in the UNSAT spec.
        missing_from_deps = set(cycle_edges) - dep_pairs
        if missing_from_deps:
            raise ValueError(
                f"unsat_certificate cycle edges {sorted(missing_from_deps, key=str)!r} "
                "are not declared in dependencies"
            )

    def _check_unsat_twin(self) -> None:
        """Validate unsat_twin structural consistency and cycle edge containment."""
        if self.unsat_twin is None:
            return
        entity_set = set(self.entities)
        if set(self.unsat_twin.entities) != entity_set:
            raise ValueError("unsat_twin entities do not match spec entities")
        if self.unsat_certificate is not None:
            twin_dep_pairs = {tuple(d) for d in self.unsat_twin.dependencies}
            cycle_edges = [tuple(e) for e in self.unsat_certificate.cycle]
            missing_cycle_edges = set(cycle_edges) - twin_dep_pairs
            if missing_cycle_edges:
                raise ValueError(
                    f"unsat_certificate cycle edges {sorted(missing_cycle_edges, key=str)!r} "
                    "are missing from unsat_twin dependencies"
                )

    def _check_n_metadata(self) -> None:
        """Validate redundant metadata 'n' matches entity count when present."""
        if self.n is not None:
            if self.n != len(self.entities):
                raise ValueError(
                    f"metadata 'n' ({self.n}) does not match len(entities) ({len(self.entities)})"
                )

    @model_validator(mode="after")
    def _check_certified_invariants(self) -> "CertifiedStepPrecedenceSpec":
        self._check_certificate_modality()
        if self.sat:
            self._check_n_ord()
            self._check_ordering_coverage()
            self._check_ordering_dependencies()
            self._check_longest_path_hops()
        else:
            self._check_cycle_certificate()
        self._check_unsat_twin()
        self._check_n_metadata()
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
        description="Generate JSON schemas for step_precedence puzzle specs."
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
        help="Write schema directly to schemas/step_precedence/ directory",
    )
    args = parser.parse_args()

    schemas_dir = Path(__file__).parent.parent.parent / "schemas" / "step_precedence"

    if args.target == "input":
        schema = StepPrecedenceSpec.model_json_schema()
        out = schemas_dir / "step_precedence_spec.json"
    else:
        schema = CertifiedStepPrecedenceSpec.model_json_schema()
        out = schemas_dir / "certified_puzzle_spec.json"

    formatted = json.dumps(schema, indent=2, ensure_ascii=True)

    if args.write:
        schemas_dir.mkdir(parents=True, exist_ok=True)
        out.write_text(formatted + "\n", encoding="utf-8")
        print(f"Schema written to {out}", file=sys.stderr)
    else:
        print(formatted)
        print(
            f"\n# To write to disk: "
            f"python3 -m theories.step_precedence.spec_models {args.target} --write",
            file=sys.stderr,
        )
