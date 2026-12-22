"""
Unit tests for modular per-theory L3 pre-extract invariant hooks
(prose/adapt_invariants.py) and run_adapt_phase() multi-theory wiring.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from prose.adapt_invariants import PRE_EXTRACT_INVARIANTS, run_pre_extract_invariants
from prose.certify_prose import run_adapt_phase
from prose.prose_params import L0_THEMED_PRESET, UnsupportedParameterCombinationError
from prose.renderers import RENDERERS
from prose.template_render import render_deterministic

_THEORY_SPECS: dict[str, dict[str, Any]] = {
    "pair_exclusion": {
        "theory": "pair_exclusion",
        "objects": ["farmer", "fox", "goat"],
        "escort": "farmer",
        "predation": [["fox", "goat"]],
        "capacity": 1,
    },
    "step_precedence": {
        "theory": "step_precedence",
        "entities": ["A", "B", "C"],
        "dependencies": [["A", "B"], ["B", "C"]],
    },
    "critical_path_scheduling": {
        "theory": "critical_path_scheduling",
        "entities": ["T1", "T2"],
        "dependencies": [["T1", "T2"]],
        "durations": {"T1": 2, "T2": 3},
        "deadline": 5,
    },
    "bipartite_vertex_cover": {
        "theory": "bipartite_vertex_cover",
        "vertices": ["V1", "V2", "V3"],
        "edges": [["V1", "V2"], ["V1", "V3"]],
        "k": 1,
    },
    "weighted_exclusion": {
        "theory": "weighted_exclusion",
        "entities": ["W1", "W2"],
        "conflicts": [["W1", "W2"]],
        "weights": {"W1": 2, "W2": 4},
        "budget": 2,
    },
    "parallel_workflow_cover": {
        "theory": "parallel_workflow_cover",
        "entities": ["P1", "P2", "P3"],
        "dependencies": [["P1", "P2"]],
        "workers": 2,
    },
    "binary_clause_logic": {
        "theory": "binary_clause_logic",
        "propositions": ["PropA", "PropB"],
        "clauses": [{"type": "assertion", "lit": {"var": "PropA", "negated": False}}],
    },
    "temporal_clause_logic": {
        "theory": "temporal_clause_logic",
        "propositions": ["TempA", "TempB"],
        "horizon": 3,
        "clauses": [{"type": "assertion", "lit": {"var": "TempA", "negated": False, "step": 0}}],
    },
}


def test_pre_extract_invariants_covers_all_renderers() -> None:
    assert set(PRE_EXTRACT_INVARIANTS.keys()) == set(RENDERERS.keys())
    assert len(PRE_EXTRACT_INVARIANTS) == 8


@pytest.mark.parametrize("theory_name,spec", list(_THEORY_SPECS.items()))
def test_pre_extract_invariants_pass_on_rendered_draft(theory_name: str, spec: dict) -> None:
    draft = render_deterministic(spec, L0_THEMED_PRESET, theory_name)
    run_pre_extract_invariants(draft, spec, {}, theory_name=theory_name)


@pytest.mark.parametrize("theory_name,spec", list(_THEORY_SPECS.items()))
def test_pre_extract_invariants_fail_on_dropped_entity(theory_name: str, spec: dict) -> None:
    with pytest.raises(AssertionError):
        run_pre_extract_invariants("Empty unrelated text 1 2 3 4 5.", spec, {}, theory_name=theory_name)


def test_pre_extract_invariants_scalar_checks_and_unknown_theory() -> None:
    with pytest.raises(AssertionError, match="Deadline"):
        run_pre_extract_invariants(
            "T1 takes 2. T2 takes 3.",
            _THEORY_SPECS["critical_path_scheduling"],
            {},
        )
    with pytest.raises(AssertionError, match="Cover budget k"):
        run_pre_extract_invariants(
            "Vertices V1 V2 V3.",
            _THEORY_SPECS["bipartite_vertex_cover"],
            {},
        )
    with pytest.raises(AssertionError, match="Workers"):
        run_pre_extract_invariants(
            "Tasks P1 P2 P3.",
            _THEORY_SPECS["parallel_workflow_cover"],
            {},
        )
    with pytest.raises(AssertionError, match="Horizon"):
        run_pre_extract_invariants(
            "Propositions TempA TempB.",
            _THEORY_SPECS["temporal_clause_logic"],
            {},
        )
    with pytest.raises(UnsupportedParameterCombinationError):
        run_pre_extract_invariants("text", {"theory": "unknown"}, {})


def test_run_adapt_phase_uses_per_theory_invariant_hook() -> None:
    cps_spec = _THEORY_SPECS["critical_path_scheduling"]
    cascade_log = []
    mock_theory = MagicMock()
    mock_theory.constraint_leak_patterns.return_value = []

    with patch("prose.certify_prose.adapt", return_value="T1 and T2 take 2 and 3 units."), \
         patch("prose.certify_prose.load_theory", return_value=mock_theory), \
         patch("prose.certify_prose.prose_to_spec.extract") as mock_extract:
        passed, adapted, extracted = run_adapt_phase(
            "l0 draft",
            cps_spec,
            "critical_path_scheduling",
            {},
            adapt_model="mock-adapt",
            extract_model="mock-extract",
            cascade_log=cascade_log,
        )

    assert passed is False
    assert adapted is None
    assert extracted is None
    mock_extract.assert_not_called()
    assert "invariant_fail: Deadline" in (cascade_log[0].gate_reason or "")
