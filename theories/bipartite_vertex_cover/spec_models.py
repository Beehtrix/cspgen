"""
Pydantic v2 models for bipartite_vertex_cover puzzle specs (T1.1).

Two model classes:
  BipartiteVertexCoverSpec           -- minimal authoring input
  CertifiedBipartiteVertexCoverSpec  -- enriched output from backward_synthesizer.py
                                        and the catalog pipeline

Use model_json_schema() to regenerate schemas/bipartite_vertex_cover/*.json.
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
# Sub-models
# ---------------------------------------------------------------------------

class MatchingUnsatCertificate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["matching"]
    matching: list[list[str]] = Field(description="Vertex-disjoint matching edges [[u,v],...] proving infeasibility.")
    tau: int = Field(ge=1, strict=True, description="Matching size; equals len(matching).")
    proof: str = Field(description="One-line proof statement.")
    argument: str = Field(description="Detailed argument why no smaller cover exists.")

    @model_validator(mode="after")
    def _check_matching_structure(self) -> "MatchingUnsatCertificate":
        if len(self.matching) != self.tau:
            raise ValueError(
                f"tau ({self.tau}) does not match len(matching) ({len(self.matching)})"
            )
        # Defense-in-depth: arity is enforced by schema, asserted here against manual calls.
        for edge in self.matching:
            if len(edge) != 2:
                raise ValueError(
                    f"each matching edge must be a 2-element list [u, v]; got {edge!r}"
                )
        endpoints: list[str] = []
        for edge in self.matching:
            endpoints.extend(edge)
        if len(endpoints) != len(set(endpoints)):
            seen: set[str] = set()
            shared = []
            for v in endpoints:
                if v in seen:
                    shared.append(v)
                seen.add(v)
            raise ValueError(
                f"matching is not vertex-disjoint; shared endpoints: {sorted(set(shared), key=str)}"
            )
        return self


class VertexCoverSatCertificate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["vertex_cover"]
    cover: list[str] = Field(description="Vertex names in the minimum vertex cover.")
    proof: str = Field(description="One-line proof statement.")

    @model_validator(mode="after")
    def _check_cover_unique(self) -> "VertexCoverSatCertificate":
        if len(self.cover) != len(set(self.cover)):
            raise ValueError("sat_certificate.cover must not contain duplicate vertices")
        return self


class BipartiteVertexCoverUnitResult(BaseModel):
    """Bare solver output - what MacroDAG formal_records contain for bipartite_vertex_cover units."""

    model_config = ConfigDict(extra="forbid")

    tau: int = Field(ge=0, strict=True, description="Minimum vertex cover size tau(G).")
    Vertex_cover: list[str] | None = None
    Max_matching: list[list[str]] | None = None
    sat_certificate: Literal["SAT"] | None = None
    unsat_certificate: MatchingUnsatCertificate | None = None

    @model_validator(mode="after")
    def _check_modality(self) -> "BipartiteVertexCoverUnitResult":
        if (self.sat_certificate is None) == (self.unsat_certificate is None):
            raise ValueError(
                "exactly one of sat_certificate/unsat_certificate must be non-null"
            )
        if self.sat_certificate is not None:
            if self.Vertex_cover is None:
                raise ValueError("Vertex_cover required when sat_certificate is present")
            if len(self.Vertex_cover) != len(set(self.Vertex_cover)):
                raise ValueError("Vertex_cover must not contain duplicate vertices")
            if len(self.Vertex_cover) != self.tau:
                raise ValueError(
                    f"len(Vertex_cover) ({len(self.Vertex_cover)}) != tau ({self.tau})"
                )
        elif self.unsat_certificate is not None:
            if self.Vertex_cover is not None:
                raise ValueError("Vertex_cover must be None when unsat_certificate is present")
            if self.unsat_certificate.tau != self.tau:
                raise ValueError(
                    f"unsat_certificate.tau ({self.unsat_certificate.tau}) != tau ({self.tau})"
                )
        return self


# ---------------------------------------------------------------------------
# Core models
# ---------------------------------------------------------------------------

class BipartiteVertexCoverSpec(BaseModel):
    """Minimal authoring spec. Vertices, edges, and cover budget k."""

    model_config = ConfigDict(extra="allow")

    theory: Literal["bipartite_vertex_cover"] = "bipartite_vertex_cover"
    vertices: list[str] = Field(min_length=2, description="All vertex names. Must be unique.")
    edges: list[list[str]] = Field(
        default_factory=list,
        description="Undirected edges as [[u, v], ...]. Both endpoints must be in vertices.",
    )
    k: StrictInt = Field(ge=0, description="Vertex cover budget.")

    @model_validator(mode="after")
    def _check_authoring_invariants(self) -> "BipartiteVertexCoverSpec":
        vertex_set = set(self.vertices)

        if len(self.vertices) != len(vertex_set):
            duplicates = sorted({x for x in self.vertices if self.vertices.count(x) > 1}, key=str)
            raise ValueError(f"vertices must be unique; duplicates: {duplicates}")

        seen_edges: set[frozenset] = set()
        for edge in self.edges:
            if len(edge) != 2:
                raise ValueError(
                    f"each edge must be a 2-element list [u, v]; got {edge!r}"
                )
            u, v = edge
            if u == v:
                raise ValueError(f"self-loop not allowed: edge [{u!r}, {v!r}]")
            if not {u, v}.issubset(vertex_set):
                missing = sorted({u, v} - vertex_set, key=str)
                raise ValueError(
                    f"edge [{u!r}, {v!r}] references {missing!r} which are not in vertices"
                )
            key = frozenset({u, v})
            if key in seen_edges:
                raise ValueError(f"duplicate edge [{u!r}, {v!r}]")
            seen_edges.add(key)

        return self


class CertifiedBipartiteVertexCoverSpec(BipartiteVertexCoverSpec):
    """
    Enriched spec written by backward_synthesizer.py and the catalog pipeline.
    Inherits all BipartiteVertexCoverSpec fields.

    Vertex_cover and sat_certificate are present on SAT instances; None on UNSAT.
    unsat_certificate is present on UNSAT instances; None on SAT.
    Max_matching is present on both branches (the maximum matching used to compute tau).
    """

    model_config = ConfigDict(extra="forbid")

    tau: int = Field(ge=0, strict=True, description="Minimum vertex cover size tau(G).")
    sat: StrictBool = Field(description="Outcome flag. True when a vertex cover of size <= k exists.")
    twin_path: str | None = Field(
        default=None,
        description="Filename of the companion twin file. None for catalog entries.",
    )
    Vertex_cover: list[str] | None = Field(
        default=None,
        description="Minimum vertex cover. Present on SAT instances; None on UNSAT.",
    )
    Max_matching: list[list[str]] | None = Field(
        default=None,
        description="Maximum matching used to compute tau. Present on both branches.",
    )
    sat_certificate: VertexCoverSatCertificate | None = Field(
        default=None,
        description="Vertex cover certificate proving SAT. None on UNSAT instances.",
    )
    unsat_certificate: MatchingUnsatCertificate | None = Field(
        default=None,
        description="Matching certificate proving UNSAT. None on SAT instances.",
    )
    n: StrictInt | None = Field(default=None, ge=1, description="Vertex count. Equals len(vertices).")
    solver_agreement: str | None = Field(
        default=None,
        description="Solvers that certified this entry (e.g. 'NetworkX+Z3+BF').",
    )

    def _check_baseline_consistency(self) -> None:
        """Enforce bidirectional empty-edge baseline: edges == [] <-> tau == 0."""
        if not self.edges:
            if self.tau != 0:
                raise ValueError(f"empty edge set requires tau == 0, got {self.tau}")
            if not self.sat:
                raise ValueError("empty edge set must have sat=True")
            if self.Vertex_cover != []:
                raise ValueError(
                    f"empty edge set requires Vertex_cover == [], got {self.Vertex_cover!r}"
                )
            if self.Max_matching is not None and self.Max_matching != []:
                raise ValueError(
                    f"empty edge set requires Max_matching == [], got {self.Max_matching!r}"
                )
            return
        if self.tau == 0:
            raise ValueError("non-empty edge set requires tau >= 1, got 0")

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

    def _check_vertex_cover(self) -> None:
        vertex_set = set(self.vertices)

        if self.sat:
            if self.Vertex_cover is None:
                raise ValueError("sat=True but Vertex_cover is None")
            if len(self.Vertex_cover) != len(set(self.Vertex_cover)):
                raise ValueError("Vertex_cover must not contain duplicate vertices")
            bad = set(self.Vertex_cover) - vertex_set
            if bad:
                raise ValueError(
                    f"Vertex_cover references {sorted(bad, key=str)!r} which are not in vertices"
                )
            if len(self.Vertex_cover) != self.tau:
                raise ValueError(
                    f"len(Vertex_cover) ({len(self.Vertex_cover)}) does not match tau ({self.tau})"
                )
            if len(self.Vertex_cover) > self.k:
                raise ValueError(
                    f"len(Vertex_cover) ({len(self.Vertex_cover)}) exceeds k ({self.k})"
                )
            cover_set = set(self.Vertex_cover)
            for edge in self.edges:
                u, v = edge
                if u not in cover_set and v not in cover_set:
                    raise ValueError(
                        f"Vertex_cover does not cover edge [{u!r}, {v!r}]"
                    )
        else:
            if self.Vertex_cover is not None:
                raise ValueError("sat=False but Vertex_cover is not None")
            if self.k >= self.tau:
                raise ValueError(
                    f"sat=False requires k < tau; got k={self.k}, tau={self.tau}"
                )

    def _check_matching(self) -> None:
        if self.Max_matching is None:
            return
        vertex_set = set(self.vertices)

        edge_set: set[frozenset] = {frozenset(e) for e in self.edges}
        for edge in self.Max_matching:
            if len(edge) != 2:
                raise ValueError(
                    f"each Max_matching edge must be a 2-element list [u, v]; got {edge!r}"
                )
            u, v = edge
            if u not in vertex_set:
                raise ValueError(
                    f"Max_matching edge [{u!r}, {v!r}]: {u!r} is not in vertices"
                )
            if v not in vertex_set:
                raise ValueError(
                    f"Max_matching edge [{u!r}, {v!r}]: {v!r} is not in vertices"
                )
            if frozenset({u, v}) not in edge_set:
                raise ValueError(
                    f"Max_matching edge [{u!r}, {v!r}] is not an edge in the graph"
                )

        endpoints: list[str] = []
        for edge in self.Max_matching:
            endpoints.extend(edge)
        if len(endpoints) != len(set(endpoints)):
            seen: set[str] = set()
            shared = []
            for v in endpoints:
                if v in seen:
                    shared.append(v)
                seen.add(v)
            raise ValueError(
                f"Max_matching is not vertex-disjoint; shared endpoints: {sorted(set(shared), key=str)}"
            )

        if len(self.Max_matching) != self.tau:
            raise ValueError(
                f"len(Max_matching) ({len(self.Max_matching)}) does not match tau ({self.tau})"
            )

    def _check_n_metadata(self) -> None:
        if self.n is None:
            return
        if self.n != len(self.vertices):
            raise ValueError(
                f"metadata 'n' ({self.n}) does not match len(vertices) ({len(self.vertices)})"
            )

    def _check_certificate_linkage(self) -> None:
        if self.sat:
            sat_cert = self.sat_certificate
            vc = self.Vertex_cover
            if sat_cert is not None and vc is not None:
                if sorted(sat_cert.cover, key=str) != sorted(vc, key=str):
                    raise ValueError(
                        f"sat_certificate.cover {sorted(sat_cert.cover, key=str)!r} "
                        f"does not match Vertex_cover {sorted(vc, key=str)!r}"
                    )
        else:
            cert = self.unsat_certificate
            if cert is not None:
                if cert.tau != self.tau:
                    raise ValueError(
                        f"unsat_certificate.tau ({cert.tau}) does not match spec tau ({self.tau})"
                    )
                edge_set: set[frozenset[str]] = {frozenset(e) for e in self.edges}
                for edge in cert.matching:
                    if frozenset(edge) not in edge_set:
                        raise ValueError(
                            f"unsat_certificate.matching edge {edge!r} is not an edge in the graph"
                        )
                if self.Max_matching is not None:
                    cert_edges = {frozenset(e) for e in cert.matching}
                    match_edges = {frozenset(e) for e in self.Max_matching}
                    if cert_edges != match_edges:
                        raise ValueError(
                            "unsat_certificate.matching does not match Max_matching"
                        )

    @model_validator(mode="after")
    def _check_certified_invariants(self) -> "CertifiedBipartiteVertexCoverSpec":
        self._check_baseline_consistency()
        self._check_certificate_modality()
        self._check_vertex_cover()
        self._check_matching()
        self._check_certificate_linkage()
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
        description="Generate JSON schemas for bipartite_vertex_cover puzzle specs."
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
        help="Write schema directly to schemas/bipartite_vertex_cover/ directory",
    )
    args = parser.parse_args()

    schemas_dir = (
        Path(__file__).parent.parent.parent / "schemas" / "bipartite_vertex_cover"
    )

    if args.target == "input":
        schema = BipartiteVertexCoverSpec.model_json_schema()
        out = schemas_dir / "bipartite_vertex_cover_spec.json"
    else:
        schema = CertifiedBipartiteVertexCoverSpec.model_json_schema()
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
            f"python3 -m theories.bipartite_vertex_cover.spec_models {args.target} --write",
            file=sys.stderr,
        )
