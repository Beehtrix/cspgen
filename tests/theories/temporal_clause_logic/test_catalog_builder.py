"""
Tests for generators/temporal_clause_logic/build_annotated_catalog.py and
catalogs/temporal_clause_logic/canonical.json.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from generators.temporal_clause_logic.build_annotated_catalog import build
from theories.temporal_clause_logic.solver import TemporalClauseLogicTheory
from theories.temporal_clause_logic.spec_models import TemporalClauseLogicSemantics

_EXPECTED_TOPOLOGIES: list[dict[str, Any]] = [
    {
        "name": "temporal_pin_3_h1",
        "n": 3,
        "horizon": 1,
        "raw_clauses": 6,
        "eff_clauses": 6,
        "model": {"a": [True, False], "b": [True, True], "c": [False, True]},
        "true_count": 4,
        "scc_len": 6,
        "scc_steps": [0, 1],
    },
    {
        "name": "stepless_invariant_2_h2",
        "n": 2,
        "horizon": 2,
        "raw_clauses": 4,
        "eff_clauses": 6,
        "model": {"a": [True, True, True], "b": [True, True, True]},
        "true_count": 6,
        "scc_len": 8,
        "scc_steps": [0, 1, 2],
    },
    {
        "name": "cross_step_disjunction_3_h2",
        "n": 3,
        "horizon": 2,
        "raw_clauses": 9,
        "eff_clauses": 9,
        "model": {
            "a": [True, False, True],
            "b": [False, True, False],
            "c": [True, False, True],
        },
        "true_count": 5,
        "scc_len": 10,
        "scc_steps": [0, 1, 2],
    },
    {
        "name": "mutual_temporal_dep_2_h2",
        "n": 2,
        "horizon": 2,
        "raw_clauses": 7,
        "eff_clauses": 7,
        "model": {"a": [True, False, True], "b": [False, True, True]},
        "true_count": 4,
        "scc_len": 8,
        "scc_steps": [0, 1, 2],
    },
    {
        "name": "longer_horizon_4_h3",
        "n": 4,
        "horizon": 3,
        "raw_clauses": 7,
        "eff_clauses": 16,
        "model": {
            "a": [True, True, True, True],
            "b": [True, True, True, True],
            "c": [False, False, False, False],
            "d": [True, True, True, True],
        },
        "true_count": 12,
        "scc_len": 26,
        "scc_steps": [0, 1, 2, 3],
    },
    {
        "name": "alternating_pair_2_h1",
        "n": 2,
        "horizon": 1,
        "raw_clauses": 5,
        "eff_clauses": 5,
        "model": {"a": [True, False], "b": [False, True]},
        "true_count": 2,
        "scc_len": 8,
        "scc_steps": [0, 1],
    },
    {
        "name": "parallel_gate_4_h1",
        "n": 4,
        "horizon": 1,
        "raw_clauses": 9,
        "eff_clauses": 9,
        "model": {
            "a": [False, True],
            "b": [True, False],
            "c": [True, True],
            "d": [False, False],
        },
        "true_count": 4,
        "scc_len": 10,
        "scc_steps": [0, 1],
    },
    {
        "name": "oscillating_pair_2_h3",
        "n": 2,
        "horizon": 3,
        "raw_clauses": 7,
        "eff_clauses": 13,
        "model": {
            "a": [True, False, True, False],
            "b": [False, True, False, True],
        },
        "true_count": 4,
        "scc_len": 16,
        "scc_steps": [0, 1, 2, 3],
    },
    {
        "name": "cyclic_shift_3_h3",
        "n": 3,
        "horizon": 3,
        "raw_clauses": 13,
        "eff_clauses": 13,
        "model": {
            "a": [True, False, False, True],
            "b": [False, True, False, False],
            "c": [False, False, True, False],
        },
        "true_count": 4,
        "scc_len": 8,
        "scc_steps": [0, 1, 2, 3],
    },
    {
        "name": "stepless_cascade_4_h2",
        "n": 4,
        "horizon": 2,
        "raw_clauses": 11,
        "eff_clauses": 15,
        "model": {
            "a": [False, True, True],
            "b": [True, False, False],
            "c": [True, True, False],
            "d": [False, True, True],
        },
        "true_count": 7,
        "scc_len": 18,
        "scc_steps": [0, 1, 2],
    },
]


def _count_effective_clauses(clauses: list[dict[str, Any]], horizon: int) -> int:
    total = 0
    for clause in clauses:
        ctype = clause["type"]
        if ctype == "assertion":
            total += 1 if "step" in clause["lit"] else horizon + 1
        elif ctype == "implication":
            total += 1 if "step" in clause["ante"] else horizon + 1
        elif ctype == "disjunction":
            total += 1 if "step" in clause["literals"][0] else horizon + 1
        else:
            raise ValueError(f"unknown clause type {ctype!r}")
    return total


@pytest.fixture(scope="module")
def built_entries() -> list[dict[str, Any]]:
    return build()


def test_build_returns_ten_interleaved_entries(
    built_entries: list[dict[str, Any]],
) -> None:
    assert len(built_entries) == 20
    expected_names = [
        suffix
        for spec in _EXPECTED_TOPOLOGIES
        for suffix in (f"{spec['name']}_sat", f"{spec['name']}_unsat")
    ]
    assert [entry["name"] for entry in built_entries] == expected_names
    expected_semantics = TemporalClauseLogicSemantics().model_dump()
    for idx, entry in enumerate(built_entries):
        assert entry["sat"] is (idx % 2 == 0)
        assert entry["twin_path"] is None
        assert entry["solver_agreement"] == "NetworkX+BF"
        assert entry["semantics"] == expected_semantics


@pytest.mark.parametrize(
    "pair_idx,expected",
    list(enumerate(_EXPECTED_TOPOLOGIES)),
    ids=[spec["name"] for spec in _EXPECTED_TOPOLOGIES],
)
def test_canonical_pair_properties(
    built_entries: list[dict[str, Any]],
    pair_idx: int,
    expected: dict[str, Any],
) -> None:
    sat_entry = built_entries[2 * pair_idx]
    unsat_entry = built_entries[2 * pair_idx + 1]
    theory = TemporalClauseLogicTheory()

    assert sat_entry["n"] == expected["n"]
    assert sat_entry["horizon"] == expected["horizon"]
    assert len(sat_entry["clauses"]) == expected["raw_clauses"]
    assert (
        _count_effective_clauses(sat_entry["clauses"], sat_entry["horizon"])
        == expected["eff_clauses"]
    )
    assert sat_entry["Model"] == expected["model"]
    assert sat_entry["true_count"] == expected["true_count"]

    sat_spec = {
        "theory": "temporal_clause_logic",
        "propositions": sat_entry["propositions"],
        "horizon": sat_entry["horizon"],
        "clauses": sat_entry["clauses"],
    }
    for prop, vals in sat_entry["Model"].items():
        for step, val in enumerate(vals):
            flipped = {
                **sat_spec,
                "clauses": [
                    *sat_spec["clauses"],
                    {
                        "type": "assertion",
                        "lit": {"var": prop, "negated": val, "step": step},
                    },
                ],
            }
            assert theory.solve(flipped).sat is False

    assert unsat_entry["n"] == expected["n"]
    assert unsat_entry["horizon"] == expected["horizon"]
    assert unsat_entry["true_count"] is None
    assert theory.prefilter(unsat_entry) is True
    scc = unsat_entry["contradiction_scc"]
    assert isinstance(scc, list)
    assert len(scc) == expected["scc_len"]
    assert sorted({item["step"] for item in scc}) == expected["scc_steps"]


def test_build_is_deterministic_across_calls(
    built_entries: list[dict[str, Any]],
) -> None:
    assert build() == built_entries


def test_canonical_json_file_matches_build(
    built_entries: list[dict[str, Any]],
) -> None:
    canonical_path = (
        Path(__file__).resolve().parents[3]
        / "catalogs"
        / "temporal_clause_logic"
        / "canonical.json"
    )
    assert canonical_path.exists()
    raw_text = canonical_path.read_text(encoding="utf-8")
    assert raw_text.isascii()
    parsed = json.loads(raw_text)
    assert parsed == built_entries
