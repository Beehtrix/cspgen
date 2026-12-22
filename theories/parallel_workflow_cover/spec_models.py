"""
Pydantic v2 models for parallel_workflow_cover puzzle specs (T2.2b).

Two model classes:
  ParallelWorkflowCoverSpec           -- minimal authoring input
  CertifiedParallelWorkflowCoverSpec  -- enriched output from backward_synthesizer.py
                                         and the catalog pipeline

Use model_json_schema() to regenerate schemas/parallel_workflow_cover/*.json.
"""

from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    field_validator,
    model_validator,
)

# ---------------------------------------------------------------------------
# Pure graph helpers (no solver imports)
# ---------------------------------------------------------------------------

def _build_adj(dependencies: list[list[str]]) -> dict[str, list[str]]:
    adj: dict[str, list[str]] = {}
    for a, b in dependencies:
        adj.setdefault(a, []).append(b)
    return adj


def _reachable_from(start: str, adj: dict[str, list[str]]) -> set[str]:
    reachable: set[str] = set()
    stack = list(adj.get(start, ()))
    while stack:
        node = stack.pop()
        if node not in reachable:
            reachable.add(node)
            stack.extend(adj.get(node, ()))
    return reachable


# ---------------------------------------------------------------------------
# Sub-models
# ---------------------------------------------------------------------------

class SatCertificate(BaseModel):
    type: Literal["chain_cover"]
    cover: list[list[str]] = Field(min_length=1, description="Chain cover partition of entities.")

    @model_validator(mode="after")
    def _check_cover_structure(self) -> "SatCertificate":
        for i, chain in enumerate(self.cover):
            if not chain:
                raise ValueError(f"chain at index {i} in cover cannot be empty")
        return self


class UnsatAntichainCertificate(BaseModel):
    type: Literal["antichain"]
    members: list[str] = Field(min_length=1, description="Antichain vertices proving infeasibility.")
    proof: str = Field(description="One-line proof statement.")

    @model_validator(mode="after")
    def _check_members_structure(self) -> "UnsatAntichainCertificate":
        if len(self.members) != len(set(self.members)):
            duplicates = sorted({x for x in self.members if self.members.count(x) > 1}, key=str)
            raise ValueError(f"antichain members must be unique; duplicates: {duplicates}")
        return self


class UnsatCycleCertificate(BaseModel):
    type: Literal["cycle"]
    cycle: list[list[str]] = Field(min_length=1, description="Directed cycle edges [[u,v],...] proving no valid ordering exists.")
    proof: str = Field(description="One-line proof statement.")

    @model_validator(mode="after")
    def _check_cycle_structure(self) -> "UnsatCycleCertificate":
        # Pass 1: arity validation
        for edge in self.cycle:
            if len(edge) != 2:
                raise ValueError(f"each cycle edge must be a 2-element list [u, v]; got {edge!r}")
        # Pass 2: continuity and simplicity
        k = len(self.cycle)
        for i in range(k):
            if self.cycle[i][1] != self.cycle[(i + 1) % k][0]:
                raise ValueError(
                    f"cycle is not continuous at position {i}: "
                    f"{self.cycle[i]!r} -> {self.cycle[(i + 1) % k]!r}"
                )
        nodes = [edge[0] for edge in self.cycle]
        if len(nodes) != len(set(nodes)):
            raise ValueError(f"cycle must be simple (no repeated vertices); got {nodes}")
        return self


UnsatCertificate = Annotated[
    UnsatAntichainCertificate | UnsatCycleCertificate,
    Field(discriminator="type"),
]


class ParallelWorkflowCoverUnitResult(BaseModel):
    """Bare solver output - what MacroDAG formal_records contain for parallel_workflow_cover units."""

    model_config = ConfigDict(extra="forbid")

    Antichain_size: StrictInt | None = Field(default=None, ge=1)
    Antichain_members: list[str] | None = None
    Chain_cover: list[list[str]] | None = None
    Order: list[str] | None = None
    unsat_reason: Literal["cycle", "budget_exceeded"] | None = None
    sat_certificate: SatCertificate | None = None
    unsat_certificate: UnsatCertificate | None = None

    @model_validator(mode="after")
    def _check_modality(self) -> "ParallelWorkflowCoverUnitResult":
        if (self.sat_certificate is None) == (self.unsat_certificate is None):
            raise ValueError(
                "exactly one of sat_certificate/unsat_certificate must be non-null"
            )
        return self


# ---------------------------------------------------------------------------
# Core models
# ---------------------------------------------------------------------------

class ParallelWorkflowCoverSpec(BaseModel):
    """Minimal authoring spec. Entities, dependency pairs, and worker budget."""

    model_config = ConfigDict(extra="allow")

    theory: Literal["parallel_workflow_cover"] = "parallel_workflow_cover"
    entities: list[str] = Field(min_length=1, description="All task names. Must be unique.")
    dependencies: list[list[str]] = Field(
        default_factory=list,
        description="Ordering constraints as [[before, after], ...]. Both names must be in entities.",
    )
    workers: StrictInt = Field(ge=1, description="Worker budget (maximum parallel chains allowed).")

    @model_validator(mode="after")
    def _check_authoring_invariants(self) -> "ParallelWorkflowCoverSpec":
        entity_set = set(self.entities)

        if len(self.entities) != len(entity_set):
            duplicates = sorted({x for x in self.entities if self.entities.count(x) > 1}, key=str)
            raise ValueError(f"entities must be unique; duplicates: {duplicates}")

        dep_set: set[tuple[str, str]] = set()
        for dep in self.dependencies:
            if len(dep) != 2:
                raise ValueError(
                    f"each dependency must be a 2-element list [before, after]; got {dep!r}"
                )
            a, b = dep
            if a == b:
                raise ValueError(f"dependency [{a!r}, {b!r}] cannot link a task to itself")
            if not {a, b}.issubset(entity_set):
                missing = sorted({a, b} - entity_set, key=str)
                raise ValueError(
                    f"dependency [{a!r}, {b!r}] references {missing!r} which is not in entities"
                )
            if (a, b) in dep_set:
                raise ValueError(f"duplicate dependency [{a!r}, {b!r}]")
            dep_set.add((a, b))

        return self


class CertifiedParallelWorkflowCoverSpec(ParallelWorkflowCoverSpec):
    """
    Enriched spec written by backward_synthesizer.py and the catalog pipeline.
    Inherits all ParallelWorkflowCoverSpec fields.

    Antichain_size and Antichain_members are present on SAT and UNSAT-budget instances;
    None only on UNSAT-structural (cycle) instances.
    Chain_cover and ordering are None on all UNSAT branches.
    """

    model_config = ConfigDict(extra="forbid")

    Antichain_size: int | None = Field(
        default=None,
        ge=1,
        description="Maximum antichain size alpha(G). Present on SAT and UNSAT-budget; None on cycle UNSAT.",
    )
    Antichain_members: list[str] | None = Field(
        default=None,
        description="Antichain vertices. Present on SAT and UNSAT-budget; None on cycle UNSAT.",
    )
    Chain_cover: list[list[str]] | None = Field(
        default=None,
        description="Minimum chain cover partitioning entities. None on all UNSAT branches.",
    )
    Order: list[str] | None = Field(
        default=None,
        description="One valid topological ordering. None on all UNSAT branches.",
    )
    sat_certificate: SatCertificate | None = Field(
        default=None,
        description="Chain-cover certificate proving SAT. None on UNSAT instances.",
    )
    unsat_certificate: UnsatCertificate | None = Field(
        default=None,
        description="Antichain or cycle certificate proving UNSAT. None on SAT instances.",
    )
    sat: bool = Field(description="Outcome flag. True when chain cover exists within budget.")
    twin_path: str | None = Field(
        default=None,
        description="Filename of the companion twin file. None for catalog entries.",
    )

    # Optional catalog fields - absent in raw generator output
    name: str | None = Field(default=None, description="Human-readable topology name (catalog only).")
    n: StrictInt | None = Field(default=None, ge=1, description="Entity count. Equals len(entities).")
    solver_agreement: str | None = Field(
        default=None,
        description="Solvers that certified this entry (e.g. 'NetworkX').",
    )

    @field_validator("Antichain_size", mode="before")
    @classmethod
    def _reject_bool_antichain_size(cls, v: object) -> object:
        if isinstance(v, bool):
            raise ValueError("Antichain_size must be an integer, not bool")
        return v

    def _check_certificate_modality(self) -> None:
        """Enforce single-verdict mutual exclusivity and branch-specific field constraints."""
        if (self.sat_certificate is None) == (self.unsat_certificate is None):
            raise ValueError(
                "certified puzzle must have exactly one certificate: "
                "'sat_certificate' or 'unsat_certificate'"
            )
        if self.sat and self.sat_certificate is None:
            raise ValueError("sat=True but sat_certificate is None")
        if not self.sat and self.unsat_certificate is None:
            raise ValueError("sat=False but unsat_certificate is None")
        if self.sat_certificate is not None:
            if self.Chain_cover is None:
                raise ValueError("Chain_cover must be present on SAT instances")
            if self.Order is None:
                raise ValueError("ordering must be present on SAT instances")
        else:
            if self.Chain_cover is not None or self.Order is not None:
                raise ValueError("Chain_cover and ordering must be None on UNSAT instances")
            if isinstance(self.unsat_certificate, UnsatCycleCertificate):
                if self.Antichain_size is not None or self.Antichain_members is not None:
                    raise ValueError(
                        "Antichain_size and Antichain_members must be None on cycle UNSAT instances"
                    )

    def _check_chain_cover(self) -> None:
        """Validate Chain_cover partitions entities exactly with no duplicates."""
        if self.Chain_cover is None:
            return

        # Budget check
        if len(self.Chain_cover) > self.workers:
            raise ValueError(
                f"Chain_cover requires {len(self.Chain_cover)} chains "
                f"but workers budget is {self.workers}"
            )

        entity_set = set(self.entities)

        # 1. Chain_cover must partition entities exactly
        covered: list[str] = []
        for chain in self.Chain_cover:
            covered.extend(chain)
        if set(covered) != entity_set:
            extra = set(covered) - entity_set
            missing = entity_set - set(covered)
            raise ValueError(
                f"Chain_cover does not partition entities exactly; "
                f"extra={sorted(extra, key=str) or 'none'}, missing={sorted(missing, key=str) or 'none'}"
            )
        if len(covered) != len(self.entities):
            duplicates = sorted({v for v in covered if covered.count(v) > 1}, key=str)
            raise ValueError(
                f"Chain_cover contains duplicate entities: {duplicates}"
            )

    def _check_antichain_members(self) -> None:
        """Validate Antichain_members are a unique subset of entities."""
        if self.Antichain_members is None:
            return
        entity_set = set(self.entities)

        if len(self.Antichain_members) != len(set(self.Antichain_members)):
            duplicates = sorted(
                {x for x in self.Antichain_members if self.Antichain_members.count(x) > 1},
                key=str,
            )
            raise ValueError(f"Antichain_members must be unique; duplicates: {duplicates}")

        # 2. Antichain_members must be a subset of entities
        bad = set(self.Antichain_members) - entity_set
        if bad:
            raise ValueError(
                f"Antichain_members references {sorted(bad, key=str)!r} which are not in entities"
            )

    def _check_antichain_metadata_consistency(self) -> None:
        """Validate Antichain_size is consistent with len(Antichain_members)."""
        if self.Antichain_size is None and self.Antichain_members is None:
            return
        if (self.Antichain_size is None) != (self.Antichain_members is None):
            raise ValueError(
                "Antichain_size and Antichain_members must both be present or both be None"
            )
        if self.Antichain_size != len(self.Antichain_members):  # type: ignore[arg-type]
            raise ValueError(
                f"Antichain_size ({self.Antichain_size}) does not match "
                f"len(Antichain_members) ({len(self.Antichain_members)})"  # type: ignore[arg-type]
            )

    def _check_ordering_coverage(self) -> None:
        """Validate topological ordering element set and length match entities."""
        if self.Order is None:
            return
        entity_set = set(self.entities)

        # 3. ordering must cover exactly the entity set
        if set(self.Order) != entity_set:
            raise ValueError(
                f"ordering element set {set(self.Order)!r} "
                f"does not match entities {entity_set!r}"
            )
        if len(self.Order) != len(self.entities):
            raise ValueError(
                f"ordering length ({len(self.Order)}) "
                f"does not match entity count ({len(self.entities)})"
            )

    def _check_ordering_dependencies(self) -> None:
        """Validate topological ordering respects all declared dependency constraints."""
        if self.Order is None:
            return
        dep_pairs = {(a, b) for a, b in self.dependencies}

        # 4. ordering must respect all declared dependencies
        pos = {name: i for i, name in enumerate(self.Order)}
        for a, b in dep_pairs:
            if pos[a] > pos[b]:
                raise ValueError(
                    f"ordering violates dependency [{a!r}, {b!r}]: "
                    f"{a!r} at position {pos[a]}, {b!r} at {pos[b]}"
                )

    def _check_chain_topological_order(self) -> None:
        """Validate that tasks within each chain respect the topological ordering."""
        if self.Chain_cover is None or self.Order is None:
            return
        pos = {name: i for i, name in enumerate(self.Order)}
        for chain in self.Chain_cover:
            for i in range(len(chain) - 1):
                u, v = chain[i], chain[i + 1]
                if pos[u] > pos[v]:
                    raise ValueError(
                        f"chain {chain!r} violates topological ordering: "
                        f"{u!r} (pos {pos[u]}) appears before {v!r} (pos {pos[v]})"
                    )

    def _check_chain_reachability(self) -> None:
        """Validate that consecutive tasks in each chain are connected by a directed path."""
        if self.Chain_cover is None:
            return
        adj = _build_adj(self.dependencies)
        for chain in self.Chain_cover:
            for i in range(len(chain) - 1):
                u, v = chain[i], chain[i + 1]
                if v not in _reachable_from(u, adj):
                    raise ValueError(
                        f"chain {chain!r} pair ({u!r}, {v!r}) has no directed path in dependencies"
                    )

    def _check_sat_antichain_incomparability(self) -> None:
        """Validate SAT-branch Antichain_members are pairwise incomparable and within budget."""
        if not self.sat or self.Antichain_members is None:
            return
        if self.Antichain_size is not None and self.Antichain_size > self.workers:
            raise ValueError(
                f"Antichain_size ({self.Antichain_size}) exceeds workers ({self.workers}) on SAT spec"
            )
        adj = _build_adj(self.dependencies)
        members_set = set(self.Antichain_members)
        for m in members_set:
            comparable = _reachable_from(m, adj) & members_set
            if comparable:
                raise ValueError(
                    f"Antichain_members is not an antichain: "
                    f"{m!r} can reach {sorted(comparable, key=str)!r} via the dependency graph"
                )

    def _check_sat_certificate(self) -> None:
        """Validate SAT certificate cover partitions entities and agrees with Chain_cover."""
        if self.sat_certificate is None:
            return
        entity_set = set(self.entities)

        # 5. sat_certificate.cover must partition entities exactly
        covered: list[str] = []
        for chain in self.sat_certificate.cover:
            covered.extend(chain)
        if set(covered) != entity_set:
            raise ValueError(
                f"sat_certificate.cover does not partition entities exactly; "
                f"extra={sorted(set(covered) - entity_set, key=str) or 'none'}, "
                f"missing={sorted(entity_set - set(covered), key=str) or 'none'}"
            )
        if len(covered) != len(self.entities):
            duplicates = sorted({v for v in covered if covered.count(v) > 1}, key=str)
            raise ValueError(
                f"sat_certificate.cover contains duplicate entities: {duplicates}"
            )

        # Budget check
        if len(self.sat_certificate.cover) > self.workers:
            raise ValueError(
                f"sat_certificate.cover requires {len(self.sat_certificate.cover)} chains "
                f"but workers budget is {self.workers}"
            )

        # 5a. sat_certificate.cover must agree with Chain_cover
        if self.Chain_cover is not None and (
            {tuple(c) for c in self.sat_certificate.cover}
            != {tuple(c) for c in self.Chain_cover}
        ):
            raise ValueError("sat_certificate.cover does not match Chain_cover")

    def _check_unsat_certificate(self) -> None:
        """Validate UNSAT certificate: antichain membership and budget, or cycle edge membership."""
        if self.unsat_certificate is None:
            return
        entity_set = set(self.entities)
        dep_pairs = {(a, b) for a, b in self.dependencies}

        if isinstance(self.unsat_certificate, UnsatAntichainCertificate):
            # 6. antichain members must be a subset of entities
            bad = set(self.unsat_certificate.members) - entity_set
            if bad:
                raise ValueError(
                    f"unsat_certificate.members references {sorted(bad, key=str)!r} not in entities"
                )
            # 6a. antichain size must exceed workers to prove infeasibility
            if len(self.unsat_certificate.members) <= self.workers:
                raise ValueError(
                    f"unsat_certificate.members size ({len(self.unsat_certificate.members)}) "
                    f"must exceed workers ({self.workers}) to prove infeasibility"
                )
            # 6b. members must be pairwise incomparable (DFS reachability)
            adj = _build_adj(self.dependencies)
            members_set = set(self.unsat_certificate.members)
            for m in members_set:
                comparable = _reachable_from(m, adj) & members_set
                if comparable:
                    raise ValueError(
                        f"unsat_certificate.members is not an antichain: "
                        f"{m!r} can reach {sorted(comparable, key=str)!r} via the dependency graph"
                    )
            # 6c. cross-spec linkage: Antichain_members must agree with certificate members
            if self.Antichain_members is not None:
                if set(self.unsat_certificate.members) != set(self.Antichain_members):
                    raise ValueError(
                        "unsat_certificate.members does not match Antichain_members"
                    )

        elif isinstance(self.unsat_certificate, UnsatCycleCertificate):
            # 7. cycle edges must all be declared dependencies
            for edge in self.unsat_certificate.cycle:
                # Defense-in-depth: UnsatCycleCertificate._check_cycle_structure already validates
                # arity (Pass 1); this guard protects against future schema widening.
                if len(edge) != 2:
                    raise ValueError(
                        f"unsat_certificate.cycle edge must be a 2-element list; got {edge!r}"
                    )
                u, v = edge
                if (u, v) not in dep_pairs:
                    raise ValueError(
                        f"unsat_certificate.cycle edge ({u!r}, {v!r}) is not a declared dependency"
                    )

        else:
            raise ValueError(
                f"unsat_certificate has unexpected type {type(self.unsat_certificate).__name__!r}"
            )

    def _check_n_metadata(self) -> None:
        """Validate optional n metadata matches entity count."""
        if self.n is None:
            return

        # 8. Redundant n metadata consistency
        if self.n != len(self.entities):
            raise ValueError(
                f"metadata 'n' ({self.n}) does not match len(entities) ({len(self.entities)})"
            )

    @model_validator(mode="after")
    def _check_certified_invariants(self) -> "CertifiedParallelWorkflowCoverSpec":
        self._check_certificate_modality()
        self._check_chain_cover()
        self._check_antichain_members()
        self._check_antichain_metadata_consistency()
        self._check_ordering_coverage()
        self._check_ordering_dependencies()
        self._check_chain_topological_order()
        self._check_chain_reachability()
        self._check_sat_certificate()
        self._check_sat_antichain_incomparability()
        self._check_unsat_certificate()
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
        description="Generate JSON schemas for parallel_workflow_cover puzzle specs."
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
        help="Write schema directly to schemas/parallel_workflow_cover/ directory",
    )
    args = parser.parse_args()

    schemas_dir = (
        Path(__file__).parent.parent.parent / "schemas" / "parallel_workflow_cover"
    )

    if args.target == "input":
        schema = ParallelWorkflowCoverSpec.model_json_schema()
        out = schemas_dir / "parallel_workflow_cover_spec.json"
    else:
        schema = CertifiedParallelWorkflowCoverSpec.model_json_schema()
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
            f"python3 -m theories.parallel_workflow_cover.spec_models {args.target} --write",
            file=sys.stderr,
        )
