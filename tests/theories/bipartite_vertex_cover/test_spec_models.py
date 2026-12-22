"""
Unit tests for theories/bipartite_vertex_cover/spec_models.py.

Validates authoring, sub-model, unit-result, and certified invariants across
BipartiteVertexCoverSpec, MatchingUnsatCertificate, VertexCoverSatCertificate,
BipartiteVertexCoverUnitResult, and CertifiedBipartiteVertexCoverSpec.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from generators.bipartite_vertex_cover.backward_synthesizer import synthesize_pair
from theories.bipartite_vertex_cover.spec_models import (
    BipartiteVertexCoverSpec,
    BipartiteVertexCoverUnitResult,
    CertifiedBipartiteVertexCoverSpec,
    MatchingUnsatCertificate,
    VertexCoverSatCertificate,
)

# ---------------------------------------------------------------------------
# Fixture builders
# ---------------------------------------------------------------------------


def _authoring(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "theory": "bipartite_vertex_cover",
        "vertices": ["a", "b", "c"],
        "edges": [["a", "b"], ["b", "c"]],
        "k": 1,
    }
    data.update(overrides)
    return data


def _sat_cert(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "type": "vertex_cover",
        "cover": ["b"],
        "proof": "Koenig: |C|=1=tau(G)<=1",
    }
    data.update(overrides)
    return data


def _unsat_cert(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "type": "matching",
        "matching": [["a", "b"]],
        "tau": 1,
        "proof": "Koenig's theorem: tau=1 > k=0",
        "argument": "One matching edge requires at least 1 vertex in any cover.",
    }
    data.update(overrides)
    return data


def _certified_sat(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        **_authoring(),
        "tau": 1,
        "sat": True,
        "twin_path": None,
        "Vertex_cover": ["b"],
        "Max_matching": [["a", "b"]],
        "sat_certificate": _sat_cert(),
        "unsat_certificate": None,
        "n": 3,
        "solver_agreement": "NetworkX+Z3+BF",
    }
    data.update(overrides)
    return data


def _certified_unsat(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        **_authoring(k=0),
        "tau": 1,
        "sat": False,
        "twin_path": None,
        "Vertex_cover": None,
        "Max_matching": [["a", "b"]],
        "sat_certificate": None,
        "unsat_certificate": _unsat_cert(),
        "n": 3,
        "solver_agreement": "NetworkX+Z3+BF",
    }
    data.update(overrides)
    return data


# ---------------------------------------------------------------------------
# Authoring spec - accepts & rejects
# ---------------------------------------------------------------------------


def test_authoring_validates() -> None:
    model = BipartiteVertexCoverSpec.model_validate(_authoring())
    assert model.k == 1
    assert model.vertices == ["a", "b", "c"]


def test_authoring_allows_extra_and_zero_k() -> None:
    model = BipartiteVertexCoverSpec.model_validate(
        _authoring(edges=[], k=0, target_tau=0)
    )
    assert model.k == 0


@pytest.mark.parametrize(
    "overrides,match",
    [
        ({"theory": "wrong_theory"}, "bipartite_vertex_cover"),
        ({"vertices": ["a"]}, "at least 2"),
        ({"vertices": ["a", "a"]}, "unique"),
        ({"edges": [["a"]]}, "2-element"),
        ({"edges": [["a", "a"]]}, "self-loop"),
        ({"edges": [["a", "GHOST"]]}, "not in vertices"),
        ({"edges": [["a", "b"], ["a", "b"]]}, "duplicate edge"),
        ({"edges": [["a", "b"], ["b", "a"]]}, "duplicate edge"),
        ({"k": True}, "valid integer"),
        ({"k": False}, "valid integer"),
        ({"k": -1}, "greater_than_equal"),
    ],
)
def test_authoring_rejects(overrides: dict[str, Any], match: str) -> None:
    with pytest.raises(ValidationError, match=match):
        BipartiteVertexCoverSpec.model_validate(_authoring(**overrides))


# ---------------------------------------------------------------------------
# Sub-models & UnitResult
# ---------------------------------------------------------------------------


def test_submodels_reject_extra_fields_and_duplicates() -> None:
    with pytest.raises(ValidationError, match="extra_forbidden"):
        VertexCoverSatCertificate.model_validate(_sat_cert(extra_key=1))
    with pytest.raises(ValidationError, match="duplicate"):
        VertexCoverSatCertificate.model_validate(_sat_cert(cover=["b", "b"]))

    with pytest.raises(ValidationError, match="extra_forbidden"):
        MatchingUnsatCertificate.model_validate(_unsat_cert(extra_key=1))
    with pytest.raises(ValidationError, match="not vertex-disjoint"):
        MatchingUnsatCertificate.model_validate(
            _unsat_cert(tau=2, matching=[["a", "b"], ["b", "c"]])
        )
    with pytest.raises(ValidationError, match="does not match len"):
        MatchingUnsatCertificate.model_validate(_unsat_cert(tau=2))


def test_unit_result_accepts_sat_and_unsat() -> None:
    BipartiteVertexCoverUnitResult.model_validate(
        {
            "tau": 1,
            "Vertex_cover": ["b"],
            "Max_matching": [["a", "b"]],
            "sat_certificate": "SAT",
            "unsat_certificate": None,
        }
    )
    BipartiteVertexCoverUnitResult.model_validate(
        {
            "tau": 1,
            "Vertex_cover": None,
            "Max_matching": [["a", "b"]],
            "sat_certificate": None,
            "unsat_certificate": _unsat_cert(),
        }
    )


@pytest.mark.parametrize(
    "payload,match",
    [
        (
            {"tau": 1, "Vertex_cover": ["b"], "sat_certificate": None, "unsat_certificate": None},
            "exactly one",
        ),
        (
            {
                "tau": 1,
                "Vertex_cover": ["b"],
                "sat_certificate": "SAT",
                "unsat_certificate": _unsat_cert(),
            },
            "exactly one",
        ),
        (
            {"tau": 1, "Vertex_cover": None, "sat_certificate": "SAT", "unsat_certificate": None},
            "Vertex_cover required",
        ),
        (
            {
                "tau": 2,
                "Vertex_cover": ["b", "b"],
                "sat_certificate": "SAT",
                "unsat_certificate": None,
            },
            "duplicate",
        ),
        (
            {
                "tau": 1,
                "Vertex_cover": ["b"],
                "sat_certificate": None,
                "unsat_certificate": _unsat_cert(),
            },
            "must be None",
        ),
        (
            {
                "tau": 2,
                "Vertex_cover": None,
                "sat_certificate": None,
                "unsat_certificate": _unsat_cert(tau=1),
            },
            "unsat_certificate.tau",
        ),
    ],
)
def test_unit_result_rejects(payload: dict[str, Any], match: str) -> None:
    with pytest.raises(ValidationError, match=match):
        BipartiteVertexCoverUnitResult.model_validate(payload)


# ---------------------------------------------------------------------------
# Certified spec - accepts & forgery tests
# ---------------------------------------------------------------------------


def test_certified_base_validates() -> None:
    CertifiedBipartiteVertexCoverSpec.model_validate(_certified_sat())
    CertifiedBipartiteVertexCoverSpec.model_validate(_certified_unsat())


def test_certified_empty_graph_validates() -> None:
    CertifiedBipartiteVertexCoverSpec.model_validate(
        _certified_sat(
            vertices=["a", "b"],
            edges=[],
            k=0,
            tau=0,
            Vertex_cover=[],
            Max_matching=[],
            sat_certificate=_sat_cert(cover=[], proof="empty"),
            n=2,
        )
    )


def test_certified_rejects_extra_fields() -> None:
    with pytest.raises(ValidationError, match="extra_forbidden"):
        CertifiedBipartiteVertexCoverSpec.model_validate(
            _certified_sat(extra_spurious_key="unexpected")
        )


def test_certified_rejects_non_bool_sat() -> None:
    with pytest.raises(ValidationError, match="valid boolean"):
        CertifiedBipartiteVertexCoverSpec.model_validate(_certified_sat(sat=1))


@pytest.mark.parametrize(
    "base_fn,overrides,match",
    [
        (_certified_sat, {"tau": 0}, "requires tau >= 1"),
        (
            _certified_sat,
            {"edges": [], "tau": 1, "Vertex_cover": ["a"]},
            "empty edge set requires tau == 0",
        ),
        (_certified_sat, {"sat_certificate": None}, "exactly one certificate"),
        (_certified_sat, {"unsat_certificate": _unsat_cert()}, "exactly one certificate"),
        (_certified_sat, {"Vertex_cover": None}, "Vertex_cover is None"),
        (
            _certified_sat,
            {"k": 2, "tau": 2, "Vertex_cover": ["b", "b"], "sat_certificate": _sat_cert(cover=["b"])},
            "duplicate vertices",
        ),
        (_certified_sat, {"Vertex_cover": ["GHOST"]}, "not in vertices"),
        (_certified_sat, {"Vertex_cover": ["a", "b"]}, "does not match tau"),
        (_certified_sat, {"Vertex_cover": ["a"]}, "does not cover edge"),
        (_certified_sat, {"Max_matching": [["a", "c"]]}, "not an edge"),
        (_certified_sat, {"Max_matching": [["a", "b"], ["b", "c"]]}, "not vertex-disjoint"),
        (_certified_sat, {"Max_matching": []}, "does not match tau"),
        (
            _certified_sat,
            {"sat_certificate": _sat_cert(cover=["a"])},
            "does not match Vertex_cover",
        ),
        (_certified_sat, {"n": 99}, "does not match len"),
        (_certified_unsat, {"Vertex_cover": ["b"]}, "Vertex_cover is not None"),
        (_certified_unsat, {"k": 1}, "requires k < tau"),
        (
            _certified_unsat,
            {"unsat_certificate": _unsat_cert(matching=[["a", "c"]])},
            "not an edge in the graph",
        ),
        (
            _certified_unsat,
            {"Max_matching": [["b", "c"]]},
            "does not match Max_matching",
        ),
    ],
)
def test_certified_forgery_rejects(
    base_fn: Any,
    overrides: dict[str, Any],
    match: str,
) -> None:
    with pytest.raises(ValidationError, match=match):
        CertifiedBipartiteVertexCoverSpec.model_validate(base_fn(**overrides))


# ---------------------------------------------------------------------------
# Catalog and synthesizer sweeps
# ---------------------------------------------------------------------------


def test_synthesize_pair_tau1_validates_certified_model() -> None:
    sat_dict, unsat_dict = synthesize_pair(target_tau=1, seed=0)
    CertifiedBipartiteVertexCoverSpec.model_validate(sat_dict)
    CertifiedBipartiteVertexCoverSpec.model_validate(unsat_dict)
    assert unsat_dict["k"] == 0


def test_catalog_and_generated_files_validate() -> None:
    repo_root = Path(__file__).resolve().parents[3]
    catalog_path = repo_root / "catalogs" / "bipartite_vertex_cover" / "canonical.json"
    entries = json.loads(catalog_path.read_text(encoding="utf-8"))
    assert len(entries) > 0
    for entry in entries:
        stripped = {k: v for k, v in entry.items() if k not in ("name", "unsat_twin")}
        CertifiedBipartiteVertexCoverSpec.model_validate(stripped)
        BipartiteVertexCoverSpec.model_validate(entry["unsat_twin"])
