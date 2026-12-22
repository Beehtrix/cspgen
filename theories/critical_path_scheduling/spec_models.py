"""
Pydantic v2 models for critical_path_scheduling puzzle specs (T2.2a).

Two model classes:
  CriticalPathSchedulingSpec           -- minimal authoring input
  CertifiedCriticalPathSchedulingSpec  -- enriched output from backward_synthesizer.py
                                          and the catalog pipeline

Use model_json_schema() to regenerate schemas/critical_path_scheduling/*.json.
"""

from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    model_validator,
)

# ---------------------------------------------------------------------------
# Graph validation helpers
# ---------------------------------------------------------------------------

def _is_acyclic(entities: set[str], dep_set: set[tuple[str, str]]) -> bool:
    """
    Kahn's algorithm - bounded by finite entity set (each vertex enqueued at most once).
    Uses a guard clause to maintain flat loop nesting (R1, R3).
    """
    in_degree: dict[str, int] = {u: 0 for u in entities}
    adj: dict[str, list[str]] = {u: [] for u in entities}
    for a, b in dep_set:
        adj[a].append(b)
        in_degree[b] += 1

    queue: list[str] = [u for u in entities if in_degree[u] == 0]
    visited_count = 0
    while queue:
        curr = queue.pop()
        visited_count += 1
        for nxt in adj[curr]:
            in_degree[nxt] -= 1
            if in_degree[nxt] != 0:
                continue
            queue.append(nxt)

    return visited_count == len(entities)


# ---------------------------------------------------------------------------
# Sub-models
# ---------------------------------------------------------------------------

class CriticalPathSchedulingSemantics(BaseModel):
    """Explicit operational semantics for critical_path_scheduling specs."""

    model_config = ConfigDict(extra="forbid")

    dependency_direction: Literal["finish_to_start"] = Field(
        default="finish_to_start",
        description="Each [u, v] edge requires task u to finish before task v starts: start[v] >= start[u] + duration[u].",
    )
    deadline_inclusive: Literal[True] = Field(
        default=True,
        description="True: SAT iff makespan <= deadline.",
    )
    unlimited_parallelism: Literal[True] = Field(
        default=True,
        description="True: unbounded concurrent machines; only precedence edges constrain task overlap.",
    )

    @model_validator(mode="before")
    @classmethod
    def _reject_non_canonical_flag_types(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "dependency_direction" in data and not isinstance(data["dependency_direction"], str):
                raise ValueError(
                    f"dependency_direction must be 'finish_to_start', got {data['dependency_direction']!r}"
                )
            for field in ("deadline_inclusive", "unlimited_parallelism"):
                if field in data and not isinstance(data[field], bool):
                    raise ValueError(f"{field} must be boolean True, got {data[field]!r}")
        return data


class SatCertificate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["schedule"]
    schedule: dict[str, StrictInt] = Field(
        description="Earliest start time per entity from the CPM forward pass. All values >= 0.",
    )
    makespan: StrictInt = Field(
        ge=1,
        description="Critical path length: equals critical_path_length of the enclosing certified spec.",
    )


class UnsatCertificate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["deadline_exceeded"]
    critical_path: list[str] = Field(
        min_length=1,
        description="Vertices on the critical path that caused the deadline to be exceeded.",
    )
    critical_path_duration: StrictInt = Field(
        ge=1,
        description="Sum of vertex durations along the critical path (> deadline).",
    )
    proof: str = Field(description="One-line proof statement.")


# ---------------------------------------------------------------------------
# Core models
# ---------------------------------------------------------------------------

class CriticalPathSchedulingSpec(BaseModel):
    """Minimal authoring spec. Entities, dependency pairs, durations, deadline."""

    model_config = ConfigDict(extra="allow")

    theory: Literal["critical_path_scheduling"] = "critical_path_scheduling"
    entities: list[str] = Field(min_length=1, description="All step names. Must be unique.")
    dependencies: list[list[str]] = Field(
        default_factory=list,
        description="Ordering constraints as [[before, after], ...]. Both names must be in entities.",
    )
    durations: dict[str, StrictInt] = Field(
        description="Vertex duration w(v) >= 1 for each entity v. Keys must exactly match entities.",
    )
    deadline: StrictInt = Field(ge=1, description="Maximum allowed critical-path length.")
    semantics: CriticalPathSchedulingSemantics = Field(
        default_factory=CriticalPathSchedulingSemantics,
        description=(
            "Explicit operational semantics disambiguating finish-to-start precedence, "
            "inclusive deadline comparison (makespan <= deadline), and unlimited parallel machines."
        ),
    )

    @model_validator(mode="after")
    def _check_authoring_invariants(self) -> "CriticalPathSchedulingSpec":
        entity_set = set(self.entities)

        # Unique entities
        if len(self.entities) != len(entity_set):
            duplicates = {x for x in self.entities if self.entities.count(x) > 1}
            raise ValueError(f"entities must be unique; duplicates: {duplicates}")

        # Durations must cover exactly the entity set
        if set(self.durations.keys()) != entity_set:
            extra = set(self.durations.keys()) - entity_set
            missing = entity_set - set(self.durations.keys())
            raise ValueError(
                f"durations keys must match entities exactly; "
                f"extra={extra or 'none'}, missing={missing or 'none'}"
            )

        # All duration values >= 1
        bad = {v: w for v, w in self.durations.items() if w < 1}
        if bad:
            raise ValueError(f"all durations must be >= 1; violations: {bad}")

        # Dependencies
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
                missing_nodes = {a, b} - entity_set
                raise ValueError(
                    f"dependency [{a!r}, {b!r}] references {missing_nodes!r} which is not in entities"
                )
            if (a, b) in dep_set:
                raise ValueError(f"duplicate dependency [{a!r}, {b!r}]")
            dep_set.add((a, b))

        # Acyclicity (delegated to helper to preserve single abstraction level)
        if not _is_acyclic(entity_set, dep_set):
            raise ValueError("dependencies must form a directed acyclic graph (cycle detected)")

        return self


class UnsatTwinSpec(CriticalPathSchedulingSpec):
    """UNSAT twin spec - identical to CriticalPathSchedulingSpec but permits deadline=0."""

    model_config = ConfigDict(extra="forbid")

    deadline: StrictInt = Field(ge=0, description="Decremented deadline for UNSAT refutation (>= 0).")


class CertifiedCriticalPathSchedulingSpec(CriticalPathSchedulingSpec):
    """
    Enriched spec written by backward_synthesizer.py and the catalog pipeline.
    Inherits all CriticalPathSchedulingSpec fields.
    """

    model_config = ConfigDict(extra="forbid")

    critical_path_length: StrictInt = Field(ge=1, description="Critical path length: sum of vertex durations on the longest path.")
    critical_path: list[str] = Field(
        min_length=1,
        description="Vertices forming the critical path, in topological order.",
    )
    Order: list[str] | None = Field(
        default=None,
        min_length=1,
        description="One valid topological ordering. Same element set as entities.",
    )
    sat_certificate: SatCertificate | None = Field(default=None)
    unsat_certificate: UnsatCertificate | None = Field(
        default=None,
        description="Deadline-exceeded certificate proving the UNSAT twin is infeasible."
    )
    sat: StrictBool = Field(description="Outcome flag. True when schedule fits within deadline.")
    twin_path: str | None = Field(
        default=None,
        description="Filename of the companion twin file. None for catalog entries.",
    )

    # Optional fields - present in catalog entries, absent in raw generator output
    name: str | None = Field(default=None, description="Human-readable topology name (catalog only).")
    n: StrictInt | None = Field(default=None, ge=1, description="Entity count. Equals len(entities).")
    unsat_twin: UnsatTwinSpec | None = Field(
        default=None,
        description="The deadline-decremented spec whose UNSAT certificate is proven (catalog only).",
    )
    solver_agreement: str | None = Field(
        default=None,
        description="Solvers that certified this entry (e.g. 'NetworkX').",
    )

    def _check_critical_path_integrity(self) -> None:
        """Validate critical path vertices, uniqueness, and sequential edge membership."""
        entity_set = set(self.entities)
        dep_pairs = {(a, b) for a, b in self.dependencies}

        # 1. critical_path vertices must be known entities, unique, and form declared dependency edges
        bad_vertices = set(self.critical_path) - entity_set
        if bad_vertices:
            raise ValueError(
                f"critical_path references {bad_vertices!r} which is not in entities"
            )
        if len(self.critical_path) != len(set(self.critical_path)):
            duplicates = {x for x in self.critical_path if self.critical_path.count(x) > 1}
            raise ValueError(f"critical_path must not contain duplicate vertices; got {duplicates}")
        for i in range(len(self.critical_path) - 1):
            u, v = self.critical_path[i], self.critical_path[i + 1]
            if (u, v) not in dep_pairs:
                raise ValueError(
                    f"critical_path step ({u!r} -> {v!r}) is not a declared dependency edge"
                )

    def _check_critical_path_length(self) -> None:
        """Validate critical path length matches the sum of vertex durations."""
        # 2. critical_path_length must equal the path weight sum
        path_sum = sum(self.durations[v] for v in self.critical_path)
        if path_sum != self.critical_path_length:
            raise ValueError(
                f"critical_path_length ({self.critical_path_length}) does not match "
                f"sum of durations along critical_path ({path_sum})"
            )

    def _check_sat_feasibility(self) -> None:
        """Validate SAT feasibility condition that deadline meets or exceeds critical_path_length."""
        # 3. SAT condition: deadline >= critical_path_length
        if self.deadline < self.critical_path_length:
            raise ValueError(
                f"deadline ({self.deadline}) < critical_path_length ({self.critical_path_length}); "
                "certified spec must be SAT (deadline >= CP)"
            )

    def _check_ordering_coverage(self) -> None:
        """Validate topological ordering element set and length match entities."""
        if self.Order is None:
            raise ValueError("Order must not be None when _check_ordering_coverage is called")
        entity_set = set(self.entities)

        # 4. ordering must cover exactly the entity set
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
            raise ValueError("Order must not be None when _check_ordering_dependencies is called")
        dep_pairs = {(a, b) for a, b in self.dependencies}

        # 5. ordering must respect all declared dependencies
        pos = {name: i for i, name in enumerate(self.Order)}
        for a, b in dep_pairs:
            if pos[a] > pos[b]:
                raise ValueError(
                    f"ordering violates dependency [{a!r}, {b!r}]: "
                    f"{a!r} at position {pos[a]}, {b!r} at {pos[b]}"
                )

    def _check_unsat_feasibility(self) -> None:
        """Validate UNSAT infeasibility condition that deadline is strictly below critical_path_length."""
        if self.deadline >= self.critical_path_length:
            raise ValueError(
                f"deadline ({self.deadline}) >= critical_path_length ({self.critical_path_length}); "
                "certified UNSAT spec requires deadline < CP"
            )

    def _check_unsat_certificate(self) -> None:
        """Validate UNSAT certificate path integrity, duration sum, and deadline exceedance."""
        if self.unsat_certificate is None:
            raise ValueError("unsat_certificate must not be None when _check_unsat_certificate is called")
        entity_set = set(self.entities)
        dep_pairs = {(a, b) for a, b in self.dependencies}

        # 6. unsat_certificate: vertices in entities, unique, connected by declared edges
        unsat_cp = self.unsat_certificate.critical_path
        bad_cp = set(unsat_cp) - entity_set
        if bad_cp:
            raise ValueError(
                f"unsat_certificate.critical_path references {bad_cp!r} not in entities"
            )
        if len(unsat_cp) != len(set(unsat_cp)):
            duplicates = {x for x in unsat_cp if unsat_cp.count(x) > 1}
            raise ValueError(
                f"unsat_certificate.critical_path must not contain duplicate vertices; got {duplicates}"
            )
        for i in range(len(unsat_cp) - 1):
            u, v = unsat_cp[i], unsat_cp[i + 1]
            if (u, v) not in dep_pairs:
                raise ValueError(
                    f"unsat_certificate.critical_path step ({u!r} -> {v!r}) is not a declared dependency edge"
                )

        # 6a. critical_path_duration must match vertex duration sum
        unsat_path_sum = sum(self.durations[v] for v in unsat_cp)
        if self.unsat_certificate.critical_path_duration != unsat_path_sum:
            raise ValueError(
                f"unsat_certificate.critical_path_duration ({self.unsat_certificate.critical_path_duration}) "
                f"does not match sum of durations along critical_path ({unsat_path_sum})"
            )

        # 6b. critical_path_duration must exceed the twin/UNSAT deadline to prove infeasibility
        twin_deadline = (
            self.unsat_twin.deadline
            if self.unsat_twin is not None
            else self.deadline
        )
        if self.unsat_certificate.critical_path_duration <= twin_deadline:
            raise ValueError(
                f"unsat_certificate.critical_path_duration ({self.unsat_certificate.critical_path_duration}) "
                f"must exceed twin deadline ({twin_deadline}) to prove infeasibility"
            )

    def _check_sat_certificate(self) -> None:
        """Validate SAT schedule coverage, non-negativity, precedence, CPM tightness, and makespan."""
        if self.sat_certificate is None:
            raise ValueError("sat_certificate must not be None when _check_sat_certificate is called")
        entity_set = set(self.entities)
        dep_pairs = {(a, b) for a, b in self.dependencies}

        # 7. sat_certificate schedule must cover exactly the entity set with non-negative values
        sched = self.sat_certificate.schedule
        if set(sched.keys()) != entity_set:
            extra = set(sched.keys()) - entity_set
            missing = entity_set - set(sched.keys())
            raise ValueError(
                f"sat_certificate.schedule keys must match entities exactly; "
                f"extra={extra or 'none'}, missing={missing or 'none'}"
            )
        bad_times = {v: t for v, t in sched.items() if t < 0}
        if bad_times:
            raise ValueError(
                f"sat_certificate.schedule contains negative start times: {bad_times}"
            )

        # 7a. Dependency precedence (targeted failure diagnostic)
        preds: dict[str, list[str]] = {v: [] for v in entity_set}
        for u, v in dep_pairs:
            preds[v].append(u)
            if sched[v] < sched[u] + self.durations[u]:
                raise ValueError(
                    f"sat_certificate.schedule violates dependency [{u!r}, {v!r}]: "
                    f"{v!r} starts at {sched[v]}, but {u!r} ends at "
                    f"{sched[u] + self.durations[u]} (start {sched[u]} + duration {self.durations[u]})"
                )

        # 7b. CPM forward-pass earliest start time tightness (prevents non-critical slack)
        for v in self.entities:
            expected_start = max((sched[u] + self.durations[u] for u in preds[v]), default=0)
            if sched[v] != expected_start:
                raise ValueError(
                    f"sat_certificate.schedule[{v!r}] ({sched[v]}) does not match CPM forward-pass "
                    f"earliest start time ({expected_start})"
                )

        # 8. sat_certificate makespan must equal critical_path_length and max completion time
        if self.sat_certificate.makespan != self.critical_path_length:
            raise ValueError(
                f"sat_certificate.makespan ({self.sat_certificate.makespan}) "
                f"does not match critical_path_length ({self.critical_path_length})"
            )
        max_completion = max(sched[v] + self.durations[v] for v in self.entities)
        if max_completion != self.sat_certificate.makespan:
            raise ValueError(
                f"sat_certificate.schedule max completion time ({max_completion}) "
                f"does not match makespan ({self.sat_certificate.makespan})"
            )

    def _check_n_metadata(self) -> None:
        """Validate optional n metadata matches entity count."""
        # 9. Redundant n metadata consistency
        if self.n is not None and self.n != len(self.entities):
            raise ValueError(
                f"metadata 'n' ({self.n}) does not match len(entities) ({len(self.entities)})"
            )

    def _check_unsat_twin(self) -> None:
        """Validate UNSAT twin spec structural consistency and infeasibility."""
        if self.unsat_twin is None:
            return

        entity_set = set(self.entities)
        dep_pairs = {(a, b) for a, b in self.dependencies}

        twin = self.unsat_twin
        if set(twin.entities) != entity_set:
            raise ValueError("unsat_twin entities do not match spec entities")
        if twin.durations != self.durations:
            raise ValueError("unsat_twin durations do not match spec durations")
        if {tuple(d) for d in twin.dependencies} != dep_pairs:
            raise ValueError("unsat_twin dependencies do not match spec dependencies")
        if twin.deadline >= self.critical_path_length:
            # Defense-in-depth: unreachable under model_validate because Check 6b (in _check_unsat_certificate)
            # always fires first. Proof: reaching this line requires Checks 7b+8 to have passed,
            # which establishes critical_path_length as the true CPM maximum. Then critical_path_duration <= critical_path_length
            # <= twin.deadline contradicts Check 6b's requirement (critical_path_duration > twin_deadline).
            # Retained for robustness against manual attribute mutation or pipeline bypasses.
            raise ValueError(
                f"unsat_twin.deadline ({twin.deadline}) must be < critical_path_length ({self.critical_path_length})"
            )

    def _check_certificate_modality(self) -> None:
        """Enforce single-verdict mutual exclusivity and sat-flag/certificate consistency."""
        if (self.sat_certificate is None) == (self.unsat_certificate is None):
            raise ValueError(
                "certified spec must have exactly one certificate: "
                "'sat_certificate' or 'unsat_certificate'"
            )
        if self.sat and self.sat_certificate is None:
            raise ValueError("sat=True but sat_certificate is None")
        if not self.sat and self.unsat_certificate is None:
            raise ValueError("sat=False but unsat_certificate is None")
        if self.sat and self.Order is None:
            raise ValueError("Order must be present on SAT instances")
        if not self.sat and self.Order is not None:
            raise ValueError("Order must be None on UNSAT instances")

    @model_validator(mode="after")
    def _check_certified_invariants(self) -> "CertifiedCriticalPathSchedulingSpec":
        self._check_certificate_modality()
        self._check_critical_path_integrity()
        self._check_critical_path_length()
        if self.sat:
            self._check_sat_feasibility()
            self._check_ordering_coverage()
            self._check_ordering_dependencies()
            self._check_sat_certificate()
        else:
            self._check_unsat_feasibility()
            self._check_unsat_certificate()
        self._check_n_metadata()
        self._check_unsat_twin()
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
        description="Generate JSON schemas for critical_path_scheduling puzzle specs."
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
        help="Write schema directly to schemas/critical_path_scheduling/ directory",
    )
    args = parser.parse_args()

    schemas_dir = (
        Path(__file__).parent.parent.parent / "schemas" / "critical_path_scheduling"
    )

    if args.target == "input":
        schema = CriticalPathSchedulingSpec.model_json_schema()
        out = schemas_dir / "critical_path_scheduling_spec.json"
    else:
        schema = CertifiedCriticalPathSchedulingSpec.model_json_schema()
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
            f"python3 -m theories.critical_path_scheduling.spec_models {args.target} --write",
            file=sys.stderr,
        )
