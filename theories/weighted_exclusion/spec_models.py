"""
Pydantic v2 models for weighted_exclusion puzzle specs (T1.2b).

Three primary model classes:
  WeightedExclusionSpec           -- minimal authoring input
  CertifiedWeightedExclusionSpec  -- enriched output from backward_synthesizer.py
                                     and the catalog pipeline
  WeightedExclusionUnitResult     -- bare solver formal_record for MacroDAG units

Use model_json_schema() to regenerate schemas/weighted_exclusion/*.json.
"""

import math
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    model_validator,
)

PosFloat = Annotated[float, Field(gt=0, strict=True, allow_inf_nan=False)]
NonNegFloat = Annotated[float, Field(ge=0, strict=True, allow_inf_nan=False)]


def _find_duplicates(items: list[str]) -> list[str]:
    """Return sorted duplicate entries from items in a single O(n) pass."""
    seen: set[str] = set()
    dups: set[str] = set()
    for item in items:
        if item in seen:
            dups.add(item)
        else:
            seen.add(item)
    return sorted(dups, key=str)


def _validate_partition_pair(
    pair: tuple[list[str], list[str]],
    label: str,
) -> tuple[set[str], set[str]]:
    """Validate that both partition sides are duplicate-free and disjoint."""
    left, right = pair
    left_dups = _find_duplicates(left)
    if left_dups:
        raise ValueError(f"{label}[0] contains duplicate entities: {left_dups}")
    right_dups = _find_duplicates(right)
    if right_dups:
        raise ValueError(f"{label}[1] contains duplicate entities: {right_dups}")
    left_set = set(left)
    right_set = set(right)
    overlap = left_set & right_set
    if overlap:
        raise ValueError(f"{label} sides overlap: {sorted(overlap, key=str)}")
    return left_set, right_set


def _exceeds_capacity(flow: float, cap: float) -> bool:
    """Return True when flow exceeds capacity beyond floating-point tolerance."""
    return flow > cap and not math.isclose(flow, cap, rel_tol=1e-9, abs_tol=1e-12)


def _nonzero_flow_edges(
    flow_dict: dict[str, dict[str, float]],
) -> dict[tuple[str, str], float]:
    """Extract positive-flow (src, dst) edges for dense/sparse comparison."""
    edges: dict[tuple[str, str], float] = {}
    for src, inner in flow_dict.items():
        for dst, val in inner.items():
            if val > 0:
                edges[(src, dst)] = val
    return edges


def _flows_equivalent(
    f1: dict[str, dict[str, float]],
    f2: dict[str, dict[str, float]],
) -> bool:
    """Return True when two flow dicts agree on all positive-flow edges."""
    edges1 = _nonzero_flow_edges(f1)
    edges2 = _nonzero_flow_edges(f2)
    if set(edges1.keys()) != set(edges2.keys()):
        return False
    return all(
        math.isclose(val, edges2[edge], rel_tol=1e-9, abs_tol=1e-9)
        for edge, val in edges1.items()
    )


def _validate_flow_bipartition_structure(
    flow_dict: dict[str, dict[str, float]],
    bipartition: tuple[list[str], list[str]],
    cut_weight: float,
) -> None:
    """Validate flow_dict bipartition support and strong duality |f*| == cut_weight."""
    v_left = set(bipartition[0])
    v_right = set(bipartition[1])
    all_entities = v_left | v_right
    total_flow = 0.0
    for src, inner in flow_dict.items():
        if src not in all_entities:
            raise ValueError(
                f"flow_dict source {src!r} not in bipartition entities"
            )
        if src in v_right:
            if inner:
                raise ValueError(
                    f"flow_dict right-side entity {src!r} must not have outgoing flow"
                )
            continue
        for dst, val in inner.items():
            if dst not in v_right:
                raise ValueError(
                    f"flow_dict edge ({src!r}, {dst!r}) target is not in V_R"
                )
            total_flow += val
    if not math.isclose(total_flow, cut_weight, rel_tol=1e-9, abs_tol=1e-9):
        raise ValueError(
            f"total flow {total_flow} != cut_weight {cut_weight}"
        )


# ---------------------------------------------------------------------------
# Sub-models
# ---------------------------------------------------------------------------


class WeightedExclusionSemantics(BaseModel):
    """Explicit operational semantics for weighted_exclusion specs."""

    model_config = ConfigDict(extra="forbid")

    budget_inclusive: Literal[True] = Field(
        default=True,
        description="True: SAT iff selected vertex cover total weight <= budget.",
    )
    conflicts_undirected: Literal[True] = Field(
        default=True,
        description="True: each [u, v] pair in conflicts is symmetric / unordered.",
    )
    cover_requirement: Literal["at_least_one_endpoint_per_conflict"] = Field(
        default="at_least_one_endpoint_per_conflict",
        description=(
            "For every conflict [u, v], at least one of u or v must be included in the cover."
        ),
    )

    @model_validator(mode="before")
    @classmethod
    def _reject_non_canonical_flag_types(cls, data: Any) -> Any:
        if isinstance(data, dict):
            for field in ("budget_inclusive", "conflicts_undirected"):
                if field in data and not isinstance(data[field], bool):
                    raise ValueError(f"{field} must be boolean True, got {data[field]!r}")
            if "cover_requirement" in data and not isinstance(
                data["cover_requirement"], str
            ):
                raise ValueError(
                    "cover_requirement must be 'at_least_one_endpoint_per_conflict', "
                    f"got {data['cover_requirement']!r}"
                )
        return data


class MinCutUnsatCertificate(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    type: Literal["min_cut"]
    cut_weight: PosFloat = Field(description="Min cut weight; equals tau_w(G).")
    bipartition: tuple[list[str], list[str]] = Field(
        description="(V_L, V_R) sorted entity name lists."
    )
    cut_partition: tuple[list[str], list[str]] = Field(
        description="(S\\{s}, T\\{t}) sorted entity name lists."
    )
    flow_dict: dict[str, dict[str, NonNegFloat]] = Field(
        description="Entity-to-entity flows (s and t rows stripped)."
    )
    proof: str = Field(description="One-line proof statement.")
    argument: str = Field(description="Detailed argument why no lighter cover exists.")

    def _check_partitions(self) -> None:
        """Validate bipartition and cut_partition disjointness and entity coverage."""
        # 1. Bipartition sides must be duplicate-free, disjoint, and non-empty.
        v_left, v_right = _validate_partition_pair(self.bipartition, "bipartition")
        if not v_left or not v_right:
            raise ValueError(
                "bipartition must have non-empty sides on an UNSAT certificate"
            )

        # 2. Cut partition sides must be duplicate-free, disjoint, and cover V_L | V_R.
        s_ent, t_ent = _validate_partition_pair(self.cut_partition, "cut_partition")
        if (s_ent | t_ent) != (v_left | v_right):
            raise ValueError("cut_partition must cover all entities in bipartition")

    def _check_flow_structure(self) -> None:
        """Validate flow_dict bipartition support and strong duality |f*| == cut_weight."""
        # 3. Flow entries must originate in V_L, target V_R, and sum to cut_weight.
        _validate_flow_bipartition_structure(
            self.flow_dict, self.bipartition, self.cut_weight
        )

    @model_validator(mode="after")
    def _check_certificate_structure(self) -> "MinCutUnsatCertificate":
        self._check_partitions()
        self._check_flow_structure()
        return self


class WeightedExclusionSatCertificate(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    type: Literal["min_cover"]
    cover: list[str] = Field(description="Entity names in the minimum weighted cover.")
    cover_weight: NonNegFloat = Field(
        description="Total weight of the cover; equals tau_w(G)."
    )
    proof: str = Field(description="One-line proof statement.")

    @model_validator(mode="after")
    def _check_cover_consistency(self) -> "WeightedExclusionSatCertificate":
        # 1. Cover must not contain duplicate entities.
        dups = _find_duplicates(self.cover)
        if dups:
            raise ValueError(f"cover must not contain duplicate entities: {dups}")

        # 2. Empty cover iff cover_weight == 0.
        if not self.cover and self.cover_weight != 0:
            raise ValueError(
                f"empty cover requires cover_weight == 0, got {self.cover_weight}"
            )
        if self.cover and self.cover_weight <= 0:
            raise ValueError(
                f"non-empty cover requires cover_weight > 0, got {self.cover_weight}"
            )
        return self


class WeightedExclusionUnitResult(BaseModel):
    """Bare solver output -- what MacroDAG formal_records contain for weighted_exclusion units."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    cut_weight: NonNegFloat = Field(
        description="Min weighted vertex cover weight tau_w(G)."
    )
    Cut_weight: NonNegFloat | None = Field(
        default=None,
        description="Out-port value: equals cut_weight on SAT; None on UNSAT.",
    )
    cover: list[str] | None = None
    bipartition: tuple[list[str], list[str]] = Field(
        description="(V_L, V_R) sorted entity name lists. Present on all outputs."
    )
    flow_dict: dict[str, dict[str, NonNegFloat]] = Field(
        description="Entity-to-entity max-flow co-certificate (s and t rows stripped). Present on all outputs."
    )
    sat_certificate: Literal["SAT"] | None = None
    unsat_certificate: MinCutUnsatCertificate | None = None

    def _check_certificate_xor(self) -> None:
        """Verify exactly one certificate is present and bipartition sides are valid."""
        # 1. Exactly one of sat_certificate / unsat_certificate must be non-null.
        if (self.sat_certificate is None) == (self.unsat_certificate is None):
            raise ValueError(
                "exactly one of sat_certificate/unsat_certificate must be non-null"
            )

        # 2. Bipartition sides must be duplicate-free and disjoint.
        _validate_partition_pair(self.bipartition, "bipartition")

    def _check_sat_result(self) -> None:
        """Validate SAT unit result fields and empty-cover baseline consistency."""
        if self.sat_certificate is None:
            return
        # 3. SAT outputs require Cut_weight == cut_weight and a valid duplicate-free cover.
        if self.Cut_weight is None:
            raise ValueError("Cut_weight required when sat_certificate is present")
        if not math.isclose(self.Cut_weight, self.cut_weight, rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError(
                f"Cut_weight {self.Cut_weight} != cut_weight {self.cut_weight}"
            )
        if self.cover is None:
            raise ValueError("cover required when sat_certificate is present")
        dups = _find_duplicates(self.cover)
        if dups:
            raise ValueError(f"cover must not contain duplicate entities: {dups}")
        all_entities = set(self.bipartition[0]) | set(self.bipartition[1])
        unknown = set(self.cover) - all_entities
        if unknown:
            raise ValueError(
                f"cover references unknown entities: {sorted(unknown, key=str)}"
            )
        if (len(self.cover) == 0) != (self.cut_weight == 0):
            raise ValueError(
                f"empty cover iff cut_weight == 0; got cover={self.cover!r}, "
                f"cut_weight={self.cut_weight}"
            )
        _validate_flow_bipartition_structure(
            self.flow_dict, self.bipartition, self.cut_weight
        )

    def _check_unsat_result(self) -> None:
        """Validate UNSAT unit result fields and linkage with unsat_certificate."""
        if self.unsat_certificate is None:
            return
        # 4. UNSAT outputs require Cut_weight=None, cover=None, cut_weight > 0, and cert match.
        if self.Cut_weight is not None:
            raise ValueError("Cut_weight must be None when unsat_certificate is present")
        if self.cover is not None:
            raise ValueError("cover must be None when unsat_certificate is present")
        if self.cut_weight <= 0:
            raise ValueError(f"UNSAT cut_weight must be > 0, got {self.cut_weight}")
        if not math.isclose(
            self.unsat_certificate.cut_weight, self.cut_weight, rel_tol=1e-9, abs_tol=1e-9
        ):
            raise ValueError(
                f"unsat_certificate.cut_weight {self.unsat_certificate.cut_weight} "
                f"!= cut_weight {self.cut_weight}"
            )
        spec_bp = (set(self.bipartition[0]), set(self.bipartition[1]))
        cert_bp = (
            set(self.unsat_certificate.bipartition[0]),
            set(self.unsat_certificate.bipartition[1]),
        )
        if spec_bp != cert_bp:
            raise ValueError(
                "bipartition mismatch between unit result and unsat_certificate"
            )
        if not _flows_equivalent(self.flow_dict, self.unsat_certificate.flow_dict):
            raise ValueError(
                "flow_dict mismatch between unit result and unsat_certificate"
            )

    @model_validator(mode="after")
    def _check_modality(self) -> "WeightedExclusionUnitResult":
        self._check_certificate_xor()
        self._check_sat_result()
        self._check_unsat_result()
        return self


# ---------------------------------------------------------------------------
# Core models
# ---------------------------------------------------------------------------


class WeightedExclusionSpec(BaseModel):
    """Minimal authoring spec. Entities, conflicts, per-entity weights, and budget."""

    model_config = ConfigDict(extra="allow", allow_inf_nan=False)

    theory: Literal["weighted_exclusion"] = "weighted_exclusion"
    entities: list[str] = Field(min_length=2, description="All entity names. Must be unique.")
    conflicts: list[list[str]] = Field(
        default_factory=list,
        description="Undirected conflicts as [[u, v], ...]. Endpoints must be in entities.",
    )
    weights: dict[str, PosFloat] = Field(
        description="Per-entity weights. All entity names present; all values > 0."
    )
    budget: NonNegFloat = Field(description="Weight budget W >= 0.")
    semantics: WeightedExclusionSemantics = Field(
        default_factory=WeightedExclusionSemantics,
        description=(
            "Explicit operational semantics disambiguating inclusive budget "
            "(total weight <= budget), undirected conflicts, and vertex-cover "
            "endpoint inclusion."
        ),
    )

    @model_validator(mode="after")
    def _check_authoring_invariants(self) -> "WeightedExclusionSpec":
        # 1. Entities must be unique.
        duplicates = _find_duplicates(self.entities)
        if duplicates:
            raise ValueError(f"entities must be unique; duplicates: {duplicates}")

        entity_set = set(self.entities)

        # 2. Conflicts must be valid undirected pairs without self-loops or duplicates.
        seen_conflicts: set[frozenset[str]] = set()
        for conflict in self.conflicts:
            if len(conflict) != 2:
                raise ValueError(
                    f"each conflict must be a 2-element list [u, v]; got {conflict!r}"
                )
            u, v = conflict
            if u == v:
                raise ValueError(f"self-loop not allowed: conflict [{u!r}, {v!r}]")
            if not {u, v}.issubset(entity_set):
                missing = sorted({u, v} - entity_set, key=str)
                raise ValueError(
                    f"conflict [{u!r}, {v!r}] references {missing!r} not in entities"
                )
            key = frozenset({u, v})
            if key in seen_conflicts:
                raise ValueError(f"duplicate conflict [{u!r}, {v!r}]")
            seen_conflicts.add(key)

        # 3. Weights must cover entities bidirectionally and be strictly positive.
        if set(self.weights.keys()) != entity_set:
            extra = sorted(set(self.weights.keys()) - entity_set, key=str)
            missing = sorted(entity_set - set(self.weights.keys()), key=str)
            raise ValueError(
                f"weights keys must exactly match entities; extra={extra!r}, missing={missing!r}"
            )
        for entity, w in self.weights.items():
            if w <= 0:
                raise ValueError(f"weight for {entity!r} must be > 0, got {w}")

        return self


class CertifiedWeightedExclusionSpec(WeightedExclusionSpec):
    """
    Enriched spec written by backward_synthesizer.py and the catalog pipeline.
    Inherits all WeightedExclusionSpec fields.

    For SAT:  cover, bipartition, flow_dict, sat_certificate are present;
              cut_partition and unsat_certificate are None.
              Strong duality (|f*| == cover_weight == cut_weight) certifies exact SAT
              optimality (tau_w(G) = w(cover)) in O(|V|+|E|) without re-running a solver.
    For UNSAT: bipartition, cut_partition, flow_dict, unsat_certificate are present;
               cover and sat_certificate are None.
    bipartition and flow_dict are required on both branches.
    """

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    cut_weight: NonNegFloat = Field(
        description="Min weighted vertex cover weight tau_w(G)."
    )
    sat: StrictBool = Field(
        description="True when a weighted cover of total weight <= budget exists."
    )
    twin_path: str | None = Field(
        default=None,
        description="Filename of the companion twin file. None for catalog entries.",
    )
    cover: list[str] | None = Field(
        default=None,
        description="Minimum weighted cover. Present on SAT instances; None on UNSAT.",
    )
    bipartition: tuple[list[str], list[str]] = Field(
        description="(V_L, V_R) sorted. Required on both SAT and UNSAT."
    )
    cut_partition: tuple[list[str], list[str]] | None = Field(
        default=None,
        description="(S\\{s}, T\\{t}) sorted. Required on UNSAT instances; None on SAT.",
    )
    flow_dict: dict[str, dict[str, NonNegFloat]] = Field(
        description=(
            "Entity-to-entity max-flow co-certificate (s and t rows stripped). "
            "Required on both SAT and UNSAT."
        )
    )
    sat_certificate: WeightedExclusionSatCertificate | None = Field(
        default=None,
        description="Cover certificate proving SAT. None on UNSAT instances.",
    )
    unsat_certificate: MinCutUnsatCertificate | None = Field(
        default=None,
        description="Min-cut certificate proving UNSAT. None on SAT instances.",
    )
    n: StrictInt | None = Field(
        default=None, ge=2, description="Entity count. Equals len(entities)."
    )
    solver_agreement: str | None = Field(
        default=None,
        description="Solvers that certified this entry (e.g. 'NetworkX').",
    )
    name: str | None = Field(
        default=None,
        description="Catalog entry name (catalog only).",
    )

    def _check_bipartition(self) -> None:
        """Validate bipartition disjointness, full entity coverage, and crossing conflicts."""
        # 1. Bipartition sides must be duplicate-free, disjoint, and cover entities.
        v_left, v_right = _validate_partition_pair(self.bipartition, "bipartition")
        entity_set = set(self.entities)
        if (v_left | v_right) != entity_set:
            raise ValueError("bipartition must cover all entities")

        # Every conflict must cross between V_L and V_R (forces both sides non-empty when E != empty).
        for conflict in self.conflicts:
            u, v = conflict[0], conflict[1]
            if not ((u in v_left and v in v_right) or (u in v_right and v in v_left)):
                raise ValueError(
                    f"conflict [{u!r}, {v!r}] does not cross bipartition sides"
                )

    def _check_baseline_consistency(self) -> None:
        """Enforce bidirectional empty-conflict baseline: conflicts == [] <-> cut_weight == 0."""
        # 2. Bidirectional consistency between conflicts cardinality and cut_weight.
        if not self.conflicts:
            if not self.sat:
                raise ValueError("empty conflict graph must have sat=True")
            if self.cut_weight != 0:
                raise ValueError(
                    f"empty conflict graph requires cut_weight == 0, got {self.cut_weight}"
                )
            if self.cover != []:
                raise ValueError(
                    f"empty conflict graph requires cover == [], got {self.cover!r}"
                )
            return
        if self.cut_weight <= 0:
            raise ValueError(
                f"non-empty conflict graph requires cut_weight > 0, got {self.cut_weight}"
            )

    def _check_sat_cover(self) -> None:
        """Validate SAT field gating, duplicate-free cover, budget bound, and conflict coverage."""
        if not self.sat:
            return
        # 3. SAT cover structural and budget invariants.
        if self.cover is None:
            raise ValueError("cover required when sat=True")
        if self.cut_partition is not None:
            raise ValueError("cut_partition must be None when sat=True")
        dups = _find_duplicates(self.cover)
        if dups:
            raise ValueError(f"cover must not contain duplicate entities: {dups}")
        entity_set = set(self.entities)
        unknown = set(self.cover) - entity_set
        if unknown:
            raise ValueError(
                f"cover references unknown entities: {sorted(unknown, key=str)}"
            )
        cover_weight = sum(self.weights[v] for v in self.cover)
        if cover_weight > self.budget:
            raise ValueError(
                f"cover weight {cover_weight} exceeds budget {self.budget}"
            )
        if not math.isclose(cover_weight, self.cut_weight, rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError(
                f"sum of cover weights {cover_weight} != cut_weight {self.cut_weight}"
            )
        cover_set = set(self.cover)
        for conflict in self.conflicts:
            u, v = conflict[0], conflict[1]
            if u not in cover_set and v not in cover_set:
                raise ValueError(f"conflict [{u!r}, {v!r}] not covered by cover")

    def _check_sat_optimality_bounds(self) -> None:
        """Validate O(|V|+|E|) necessary SAT optimality bounds as fast-fail diagnostics."""
        if not self.sat or self.cover is None or not self.conflicts:
            return
        # 4. Cover weight cannot beat either bipartition side; no isolated vertices in cover.
        v_left, v_right = self.bipartition
        left_weight = sum(self.weights[u] for u in v_left)
        right_weight = sum(self.weights[v] for v in v_right)
        min_side = min(left_weight, right_weight)
        cover_weight = sum(self.weights[v] for v in self.cover)
        if cover_weight > min_side and not math.isclose(
            cover_weight, min_side, rel_tol=1e-9, abs_tol=1e-9
        ):
            raise ValueError(
                f"suboptimal cover weight {cover_weight} exceeds min bipartition "
                f"side weight {min_side}"
            )
        active_entities = {u for conflict in self.conflicts for u in conflict}
        isolated = [v for v in self.cover if v not in active_entities]
        if isolated:
            raise ValueError(
                f"suboptimal cover includes isolated degree-0 entities: "
                f"{sorted(isolated, key=str)}"
            )

    def _check_sat_certificate_linkage(self) -> None:
        """Validate SAT certificate presence and consistency with top-level cover/cut_weight."""
        if not self.sat:
            return
        # 5. SAT certificate linkage.
        if self.sat_certificate is None:
            raise ValueError("sat_certificate required when sat=True")
        if self.unsat_certificate is not None:
            raise ValueError("unsat_certificate must be None when sat=True")
        if self.cover is None:
            raise ValueError("cover required when sat=True")
        if not math.isclose(
            self.cut_weight, self.sat_certificate.cover_weight, rel_tol=1e-9, abs_tol=1e-9
        ):
            raise ValueError(
                f"cut_weight {self.cut_weight} != sat_certificate.cover_weight "
                f"{self.sat_certificate.cover_weight}"
            )
        if set(self.cover) != set(self.sat_certificate.cover):
            raise ValueError(
                f"cover {self.cover!r} != sat_certificate.cover {self.sat_certificate.cover!r}"
            )

    def _check_unsat_cut_partition(self) -> None:
        """Validate UNSAT field gating, cut_partition, and reconstructed cover C*."""
        if self.sat:
            return
        # 6. UNSAT cut_partition and C* reconstruction invariants.
        if self.budget >= self.cut_weight:
            raise ValueError(
                f"UNSAT requires budget < cut_weight; got budget={self.budget}, "
                f"cut_weight={self.cut_weight}"
            )
        if self.cover is not None:
            raise ValueError("cover must be None when sat=False")
        if self.cut_partition is None:
            raise ValueError("cut_partition required when sat=False")
        s_ent, t_ent = _validate_partition_pair(self.cut_partition, "cut_partition")
        entity_set = set(self.entities)
        if (s_ent | t_ent) != entity_set:
            raise ValueError("cut_partition must cover all entities")
        v_left = set(self.bipartition[0])
        v_right = set(self.bipartition[1])
        c_star = (v_left & t_ent) | (v_right & s_ent)
        for conflict in self.conflicts:
            u, v = conflict[0], conflict[1]
            if u not in c_star and v not in c_star:
                raise ValueError(
                    f"reconstructed C* does not cover conflict [{u!r}, {v!r}]"
                )
        c_star_weight = sum(self.weights[v] for v in c_star)
        if not math.isclose(c_star_weight, self.cut_weight, rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError(
                f"reconstructed C* weight {c_star_weight} != cut_weight {self.cut_weight}"
            )

    def _check_flow_duality(self) -> None:
        """Validate flow_dict conflict support, vertex capacities, and |f*| == cut_weight on both SAT and UNSAT."""
        # 7. Flow support, capacity bounds, and strong duality (SAT and UNSAT).
        v_right = set(self.bipartition[1])
        entity_set = set(self.entities)
        conflict_set = {frozenset((c[0], c[1])) for c in self.conflicts}
        in_flow: dict[str, float] = {v: 0.0 for v in v_right}
        total_flow = 0.0

        for src, inner in self.flow_dict.items():
            if src not in entity_set:
                raise ValueError(f"flow_dict source {src!r} not in entities")
            if src in v_right:
                if inner:
                    raise ValueError(
                        f"flow_dict right-side entity {src!r} must not have outgoing flow"
                    )
                continue
            out_u = 0.0
            for dst, val in inner.items():
                if dst not in v_right:
                    raise ValueError(
                        f"flow_dict target {dst!r} for {src!r} is not in V_R"
                    )
                if frozenset({src, dst}) not in conflict_set:
                    raise ValueError(
                        f"flow_dict edge ({src!r}, {dst!r}) is not a declared conflict"
                    )
                out_u += val
                in_flow[dst] += val
            if _exceeds_capacity(out_u, self.weights[src]):
                raise ValueError(
                    f"outflow from {src!r} ({out_u}) exceeds weight {self.weights[src]}"
                )
            total_flow += out_u

        for v, inflow_v in in_flow.items():
            if _exceeds_capacity(inflow_v, self.weights[v]):
                raise ValueError(
                    f"inflow to {v!r} ({inflow_v}) exceeds weight {self.weights[v]}"
                )
        if not math.isclose(total_flow, self.cut_weight, rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError(
                f"total flow {total_flow} != cut_weight {self.cut_weight}"
            )

    def _check_unsat_certificate_linkage(self) -> None:
        """Validate UNSAT certificate presence and cross-field equivalence."""
        if self.sat:
            return
        # 8. UNSAT certificate linkage (order-invariant partitions and normalized flow).
        if self.unsat_certificate is None:
            raise ValueError("unsat_certificate required when sat=False")
        if self.sat_certificate is not None:
            raise ValueError("sat_certificate must be None when sat=False")
        if self.cut_partition is None:
            raise ValueError("cut_partition required when sat=False")
        if not math.isclose(
            self.unsat_certificate.cut_weight, self.cut_weight, rel_tol=1e-9, abs_tol=1e-9
        ):
            raise ValueError(
                f"unsat_certificate.cut_weight {self.unsat_certificate.cut_weight} "
                f"!= cut_weight {self.cut_weight}"
            )
        spec_bp = (set(self.bipartition[0]), set(self.bipartition[1]))
        cert_bp = (
            set(self.unsat_certificate.bipartition[0]),
            set(self.unsat_certificate.bipartition[1]),
        )
        if spec_bp != cert_bp:
            raise ValueError(
                "bipartition mismatch between top-level spec and unsat_certificate"
            )
        spec_cp = (set(self.cut_partition[0]), set(self.cut_partition[1]))
        cert_cp = (
            set(self.unsat_certificate.cut_partition[0]),
            set(self.unsat_certificate.cut_partition[1]),
        )
        if spec_cp != cert_cp:
            raise ValueError(
                "cut_partition mismatch between top-level spec and unsat_certificate"
            )
        if not _flows_equivalent(self.flow_dict, self.unsat_certificate.flow_dict):
            raise ValueError(
                "flow_dict mismatch between top-level spec and unsat_certificate"
            )

    def _check_n_metadata(self) -> None:
        """Validate optional entity count metadata n against len(entities)."""
        if self.n is None:
            return
        # 9. Redundant count metadata check (weakest check last).
        if self.n != len(self.entities):
            raise ValueError(
                f"metadata 'n' ({self.n}) does not match len(entities) ({len(self.entities)})"
            )

    @model_validator(mode="after")
    def _check_certified_invariants(self) -> "CertifiedWeightedExclusionSpec":
        self._check_bipartition()
        self._check_baseline_consistency()
        self._check_sat_cover()
        self._check_sat_optimality_bounds()
        self._check_sat_certificate_linkage()
        self._check_unsat_cut_partition()
        self._check_flow_duality()
        self._check_unsat_certificate_linkage()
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
        description="Generate JSON schemas for weighted_exclusion puzzle specs."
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
        help="Write schema directly to schemas/weighted_exclusion/ directory",
    )
    args = parser.parse_args()

    schemas_dir = (
        Path(__file__).resolve().parent.parent.parent
        / "schemas"
        / "weighted_exclusion"
    )

    if args.target == "input":
        schema = WeightedExclusionSpec.model_json_schema()
        out = schemas_dir / "weighted_exclusion_spec.json"
    else:
        schema = CertifiedWeightedExclusionSpec.model_json_schema()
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
            f"python3 -m theories.weighted_exclusion.spec_models {args.target} --write",
            file=sys.stderr,
        )
