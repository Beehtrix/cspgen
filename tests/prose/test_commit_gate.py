"""
Commit gate: every sentence pool template must produce CRITICAL-free prose.

Covers all 24 (theory * level) combinations supported by render_deterministic:
8 Core Suite theories (pair_exclusion, step_precedence, critical_path_scheduling,
bipartite_vertex_cover, weighted_exclusion, parallel_workflow_cover,
binary_clause_logic, temporal_clause_logic) x L0/L1/L2.
Representative specs exercise all 3 pool entries per pool via CRC index.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from prose import prose_checks
from prose.certify_prose import load_theme_data
from prose.prose_params import L0_PRESET, L1_PRESET, L2_PRESET
from prose.renderers import (
    binary_clause_logic,
    bipartite_vertex_cover,
    critical_path_scheduling,
    pair_exclusion,
    parallel_workflow_cover,
    step_precedence,
    temporal_clause_logic,
    weighted_exclusion,
)
from prose.template_render import render_deterministic
from theories.base import load_theory

_SPEC_PAIR_EXCLUSION = {
    "theory": "pair_exclusion",
    "objects": ["farmer", "fox", "goat", "wolf", "sheep"],
    "escort": "farmer",
    "predation": [["fox", "goat"], ["wolf", "sheep"], ["fox", "wolf"]],
    "capacity": 1,
}

_SPEC_STEP_PRECEDENCE = {
    "theory": "step_precedence",
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "C"], ["A", "B"], ["B", "C"]],
}

_SPEC_CRITICAL_PATH_SCHEDULING = {
    "theory": "critical_path_scheduling",
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "C"], ["A", "B"], ["B", "C"]],
    "durations": {"A": 2, "B": 3, "C": 1},
    "deadline": 6,
}

_SPEC_BIPARTITE_VERTEX_COVER = {
    "theory": "bipartite_vertex_cover",
    "vertices": ["A", "B", "C", "D"],
    "edges": [["A", "B"], ["A", "C"], ["A", "D"]],
    "k": 1,
}

_SPEC_WEIGHTED_EXCLUSION = {
    "theory": "weighted_exclusion",
    "entities": ["A", "B", "C", "D"],
    "conflicts": [["A", "B"], ["A", "C"], ["A", "D"]],
    "weights": {"A": 2, "B": 1, "C": 1, "D": 1},
    "budget": 2,
}

_SPEC_PARALLEL_WORKFLOW_COVER = {
    "theory": "parallel_workflow_cover",
    "entities": ["A", "B", "C", "D"],
    "dependencies": [["A", "B"], ["A", "C"], ["A", "D"]],
    "workers": 3,
}

_SPEC_BINARY_CLAUSE_LOGIC = {
    "theory": "binary_clause_logic",
    "propositions": ["P", "Q", "R", "S", "T"],
    "clauses": [
        {"type": "assertion", "lit": {"var": "P", "negated": False}},
        {"type": "assertion", "lit": {"var": "P", "negated": True}},
        {"type": "assertion", "lit": {"var": "S", "negated": True}},
        {
            "type": "implication",
            "ante": {"var": "P", "negated": False},
            "cons": {"var": "Q", "negated": False},
        },
        {
            "type": "implication",
            "ante": {"var": "S", "negated": False},
            "cons": {"var": "P", "negated": False},
        },
        {
            "type": "implication",
            "ante": {"var": "P", "negated": False},
            "cons": {"var": "Q", "negated": True},
        },
        {
            "type": "disjunction",
            "literals": [
                {"var": "Q", "negated": True},
                {"var": "R", "negated": False},
            ],
        },
        {
            "type": "disjunction",
            "literals": [
                {"var": "P", "negated": True},
                {"var": "Q", "negated": False},
            ],
        },
        {
            "type": "disjunction",
            "literals": [
                {"var": "P", "negated": False},
                {"var": "Q", "negated": False},
            ],
        },
    ],
}

_SPEC_TEMPORAL_CLAUSE_LOGIC = {
    "theory": "temporal_clause_logic",
    "propositions": ["P", "Q", "R"],
    "horizon": 2,
    "clauses": [
        {"type": "assertion", "lit": {"var": "P", "negated": False, "step": 1}},
        {"type": "assertion", "lit": {"var": "P", "negated": False, "step": 0}},
        {"type": "assertion", "lit": {"var": "P", "negated": True, "step": 0}},
        {"type": "assertion", "lit": {"var": "Q", "negated": False}},
        {"type": "assertion", "lit": {"var": "P", "negated": False}},
        {
            "type": "implication",
            "ante": {"var": "P", "negated": False, "step": 0},
            "cons": {"var": "Q", "negated": False, "step": 1},
        },
        {
            "type": "implication",
            "ante": {"var": "P", "negated": True, "step": 1},
            "cons": {"var": "Q", "negated": True, "step": 2},
        },
        {
            "type": "implication",
            "ante": {"var": "P", "negated": False},
            "cons": {"var": "Q", "negated": False},
        },
        {
            "type": "implication",
            "ante": {"var": "Q", "negated": False},
            "cons": {"var": "P", "negated": True},
        },
        {
            "type": "disjunction",
            "literals": [
                {"var": "P", "negated": False, "step": 0},
                {"var": "Q", "negated": False, "step": 0},
            ],
        },
        {
            "type": "disjunction",
            "literals": [
                {"var": "P", "negated": False, "step": 1},
                {"var": "Q", "negated": True, "step": 1},
            ],
        },
        {
            "type": "disjunction",
            "literals": [
                {"var": "P", "negated": False},
                {"var": "Q", "negated": False},
            ],
        },
        {
            "type": "disjunction",
            "literals": [
                {"var": "P", "negated": False},
                {"var": "Q", "negated": True},
            ],
        },
    ],
}

_CASES = [
    ("pair_exclusion", L0_PRESET, _SPEC_PAIR_EXCLUSION),
    ("pair_exclusion", L1_PRESET, _SPEC_PAIR_EXCLUSION),
    ("pair_exclusion", L2_PRESET, _SPEC_PAIR_EXCLUSION),
    ("step_precedence", L0_PRESET, _SPEC_STEP_PRECEDENCE),
    ("step_precedence", L1_PRESET, _SPEC_STEP_PRECEDENCE),
    ("step_precedence", L2_PRESET, _SPEC_STEP_PRECEDENCE),
    ("critical_path_scheduling", L0_PRESET, _SPEC_CRITICAL_PATH_SCHEDULING),
    ("critical_path_scheduling", L1_PRESET, _SPEC_CRITICAL_PATH_SCHEDULING),
    ("critical_path_scheduling", L2_PRESET, _SPEC_CRITICAL_PATH_SCHEDULING),
    ("bipartite_vertex_cover", L0_PRESET, _SPEC_BIPARTITE_VERTEX_COVER),
    ("bipartite_vertex_cover", L1_PRESET, _SPEC_BIPARTITE_VERTEX_COVER),
    ("bipartite_vertex_cover", L2_PRESET, _SPEC_BIPARTITE_VERTEX_COVER),
    ("weighted_exclusion", L0_PRESET, _SPEC_WEIGHTED_EXCLUSION),
    ("weighted_exclusion", L1_PRESET, _SPEC_WEIGHTED_EXCLUSION),
    ("weighted_exclusion", L2_PRESET, _SPEC_WEIGHTED_EXCLUSION),
    ("parallel_workflow_cover", L0_PRESET, _SPEC_PARALLEL_WORKFLOW_COVER),
    ("parallel_workflow_cover", L1_PRESET, _SPEC_PARALLEL_WORKFLOW_COVER),
    ("parallel_workflow_cover", L2_PRESET, _SPEC_PARALLEL_WORKFLOW_COVER),
    ("binary_clause_logic", L0_PRESET, _SPEC_BINARY_CLAUSE_LOGIC),
    ("binary_clause_logic", L1_PRESET, _SPEC_BINARY_CLAUSE_LOGIC),
    ("binary_clause_logic", L2_PRESET, _SPEC_BINARY_CLAUSE_LOGIC),
    ("temporal_clause_logic", L0_PRESET, _SPEC_TEMPORAL_CLAUSE_LOGIC),
    ("temporal_clause_logic", L1_PRESET, _SPEC_TEMPORAL_CLAUSE_LOGIC),
    ("temporal_clause_logic", L2_PRESET, _SPEC_TEMPORAL_CLAUSE_LOGIC),
]

_IDS = [
    f"{theory}-L{preset.distribution_level}"
    for theory, preset, _ in _CASES
]


@pytest.mark.parametrize("theory,preset,spec", _CASES, ids=_IDS)
def test_sentence_pool_no_critical_findings(theory, preset, spec):
    prose = render_deterministic(spec, preset, theory)
    theory_obj = load_theory(theory)
    findings = prose_checks.check(
        prose, constraint_leak_patterns=theory_obj.constraint_leak_patterns()
    )
    critical = [f for f in findings if f.severity == "CRITICAL"]
    assert not critical, (
        f"{theory} L{preset.distribution_level}: CRITICAL findings in rendered prose:\n"
        + "\n".join(f"  [{f.rule_id}] {f.message}" for f in critical)
        + f"\n\nProse was:\n{prose}"
    )


@pytest.mark.parametrize(
    "theory,spec",
    [
        (
            "bipartite_vertex_cover",
            {"theory": "bipartite_vertex_cover", "vertices": ["A", "B"], "edges": [], "k": 0},
        ),
        (
            "weighted_exclusion",
            {
                "theory": "weighted_exclusion",
                "entities": ["A", "B"],
                "conflicts": [],
                "weights": {"A": 2, "B": 3},
                "budget": 0,
            },
        ),
        (
            "parallel_workflow_cover",
            {
                "theory": "parallel_workflow_cover",
                "entities": ["A", "B"],
                "dependencies": [],
                "workers": 2,
            },
        ),
    ],
    ids=["bipartite_vertex_cover-empty", "weighted_exclusion-empty", "parallel_workflow_cover-empty"],
)
def test_empty_relation_renders_without_critical_findings(theory, spec):
    theory_obj = load_theory(theory)
    for preset in (L0_PRESET, L1_PRESET, L2_PRESET):
        prose = render_deterministic(spec, preset, theory)
        findings = prose_checks.check(
            prose, constraint_leak_patterns=theory_obj.constraint_leak_patterns()
        )
        critical = [f for f in findings if f.severity == "CRITICAL"]
        assert not critical, f"{theory} L{preset.distribution_level} empty spec failed: {critical}"


def test_critical_path_scheduling_rejects_bad_semantics():
    bad_spec = {
        **_SPEC_CRITICAL_PATH_SCHEDULING,
        "semantics": {"deadline_inclusive": False},
    }
    with pytest.raises(ValueError, match="deadline_inclusive"):
        render_deterministic(bad_spec, L0_PRESET, "critical_path_scheduling")


def test_weighted_exclusion_rejects_bad_semantics():
    bad_spec = {
        **_SPEC_WEIGHTED_EXCLUSION,
        "semantics": {"budget_inclusive": False},
    }
    with pytest.raises(ValueError, match="budget_inclusive"):
        render_deterministic(bad_spec, L0_PRESET, "weighted_exclusion")


def test_temporal_clause_logic_rejects_bad_semantics():
    bad_spec = {
        **_SPEC_TEMPORAL_CLAUSE_LOGIC,
        "semantics": {"horizon_steps_inclusive": False},
    }
    with pytest.raises(ValueError, match="horizon_steps_inclusive"):
        render_deterministic(bad_spec, L0_PRESET, "temporal_clause_logic")


_THEMED_CASES = [
    (theory, preset, spec, theme)
    for theory, preset, spec in _CASES
    if preset in (L1_PRESET, L2_PRESET)
    for theme in ("logistics", "lab_protocol", "server_ops")
]


@pytest.mark.parametrize(
    "theory,preset,spec,theme",
    _THEMED_CASES,
    ids=[f"{t}-L{p.distribution_level}-{th}" for t, p, _, th in _THEMED_CASES],
)
def test_themed_sentence_pool_no_critical_findings(theory, preset, spec, theme):
    theme_data = load_theme_data(theory, theme, spec, strict=True)
    prose = render_deterministic(spec, preset, theory, theme_data=theme_data)
    theory_obj = load_theory(theory)
    findings = prose_checks.check(
        prose, constraint_leak_patterns=theory_obj.constraint_leak_patterns()
    )
    critical = [f for f in findings if f.severity == "CRITICAL"]
    assert not critical, (
        f"{theory} L{preset.distribution_level} theme={theme!r}: CRITICAL findings: {critical}"
    )


def _all_union_leak_patterns() -> list[tuple[str, str]]:
    seen: set[tuple[str, str]] = set()
    patterns: list[tuple[str, str]] = []
    for theory_name, _, _ in _CASES[::3]:
        for pat in load_theory(theory_name).constraint_leak_patterns():
            if pat not in seen:
                seen.add(pat)
                patterns.append(pat)
    return patterns


def test_every_renderer_template_entry_zero_findings_against_union_leaks():
    union_patterns = _all_union_leak_patterns()
    fmt_kwargs = {
        "u": "AlphaNode",
        "v": "BetaNode",
        "a": "StepOne",
        "b": "StepTwo",
        "lit": "SignalOne is active",
        "opp_lit": "SignalOne is inactive",
        "ante": "SignalOne is active",
        "cons": "SignalTwo is active",
        "opp_cons": "SignalTwo is inactive",
        "left": "SignalOne is active",
        "right": "SignalTwo is active",
        "opp_left": "SignalOne is inactive",
        "opp_right": "SignalTwo is inactive",
        "capacity": 2,
        "deadline": 6,
        "time_unit": "time units",
        "k": 2,
        "vertex_word": "vertices",
        "budget": 5,
        "worker_clause": "There are 2 available workers, ",
        "names": "SignalOne, SignalTwo",
        "horizon": 3,
    }
    simple_pools: list[tuple[str, dict[int, list[str]]]] = [
        ("pair_exclusion.POOLS", pair_exclusion.POOLS),
        ("pair_exclusion.CAPACITY_POOLS", pair_exclusion.CAPACITY_POOLS),
        ("step_precedence.POOLS", step_precedence.POOLS),
        ("critical_path_scheduling.POOLS", critical_path_scheduling.POOLS),
        ("critical_path_scheduling.DEADLINE_POOLS", critical_path_scheduling.DEADLINE_POOLS),
        ("bipartite_vertex_cover.POOLS", bipartite_vertex_cover.POOLS),
        ("bipartite_vertex_cover.COVER_BUDGET_POOLS", bipartite_vertex_cover.COVER_BUDGET_POOLS),
        ("weighted_exclusion.POOLS", weighted_exclusion.POOLS),
        ("weighted_exclusion.BUDGET_POOLS", weighted_exclusion.BUDGET_POOLS),
        ("parallel_workflow_cover.POOLS", parallel_workflow_cover.POOLS),
        ("parallel_workflow_cover.WORKERS_POOLS", parallel_workflow_cover.WORKERS_POOLS),
        ("temporal_clause_logic.HORIZON_POOLS", temporal_clause_logic.HORIZON_POOLS),
    ]
    clause_pools: list[tuple[str, dict[str, dict[int, list[str]]]]] = [
        ("binary_clause_logic.POOLS", binary_clause_logic.POOLS),
        ("temporal_clause_logic.STEPPED_POOLS", temporal_clause_logic.STEPPED_POOLS),
        ("temporal_clause_logic.STEPLESS_POOLS", temporal_clause_logic.STEPLESS_POOLS),
    ]
    for pool_name, pool_map in simple_pools:
        for lvl, templates in pool_map.items():
            for idx, tpl in enumerate(templates):
                rendered = tpl.format(**fmt_kwargs)
                findings = prose_checks.check(rendered, constraint_leak_patterns=union_patterns)
                assert findings == [], f"{pool_name}[{lvl}][{idx}]: {findings} -> {rendered}"
    for pool_name, nested_map in clause_pools:
        for ctype, level_map in nested_map.items():
            for lvl, templates in level_map.items():
                for idx, tpl in enumerate(templates):
                    rendered = tpl.format(**fmt_kwargs)
                    findings = prose_checks.check(rendered, constraint_leak_patterns=union_patterns)
                    assert findings == [], (
                        f"{pool_name}[{ctype}][{lvl}][{idx}]: {findings} -> {rendered}"
                    )


def test_singular_scalar_and_empty_relation_edge_cases_render_clean() -> None:
    union_patterns = _all_union_leak_patterns()
    edge_specs: list[tuple[str, dict[str, Any]]] = [
        ("bipartite_vertex_cover", {"theory": "bipartite_vertex_cover", "vertices": ["v0", "v1", "v2"], "edges": [["v0", "v1"]], "k": 1}),
        ("critical_path_scheduling", {"theory": "critical_path_scheduling", "entities": ["t0", "t1"], "dependencies": [], "durations": {"t0": 1, "t1": 1}, "deadline": 1}),
        ("step_precedence", {"theory": "step_precedence", "entities": ["s0", "s1"], "dependencies": []}),
        ("parallel_workflow_cover", {"theory": "parallel_workflow_cover", "entities": ["w0", "w1"], "dependencies": [], "workers": 1}),
    ]
    for theory_name, spec in edge_specs:
        for preset in (L0_PRESET, L1_PRESET, L2_PRESET):
            prose = render_deterministic(spec, preset, theory_name)
            assert prose.isascii()
            assert prose_checks.check(prose, constraint_leak_patterns=union_patterns) == []
            if theory_name == "bipartite_vertex_cover":
                assert "1 vertex" in prose and "1 vertices" not in prose
            if theory_name == "critical_path_scheduling":
                assert "1 time unit" in prose and "1 time units" not in prose
            if theory_name == "parallel_workflow_cover":
                assert "1 available worker" in prose


@pytest.mark.parametrize("theme_name", ["river", "space_station", "logistics", "lab_protocol", "server_ops"])
def test_pair_exclusion_all_themes_and_presets_clean(theme_name: str) -> None:
    from prose.prose_params import L0_THEMED_PRESET

    union_patterns = _all_union_leak_patterns()
    td = load_theme_data("pair_exclusion", theme_name, _SPEC_PAIR_EXCLUSION, strict=True)
    for preset in (L0_THEMED_PRESET, L1_PRESET, L2_PRESET):
        prose = render_deterministic(_SPEC_PAIR_EXCLUSION, preset, "pair_exclusion", theme_data=td)
        assert prose.isascii()
        assert prose_checks.check(prose, constraint_leak_patterns=union_patterns) == []


@pytest.mark.parametrize("vocab", ["fantasy_brewing", "nonsense", "xeno_cultivation", "xenoforge"])
def test_step_precedence_all_vocabs_render_clean(vocab: str) -> None:
    union_patterns = _all_union_leak_patterns()
    sp = load_theory("step_precedence")
    spec_v = sp.preprocess_spec(_SPEC_STEP_PRECEDENCE, {"vocab": vocab})
    for preset in (L0_PRESET, L1_PRESET, L2_PRESET):
        prose = render_deterministic(spec_v, preset, "step_precedence")
        assert prose.isascii()
        assert prose_checks.check(prose, constraint_leak_patterns=union_patterns) == []


@pytest.mark.parametrize(
    "theory_name",
    [
        "pair_exclusion",
        "step_precedence",
        "critical_path_scheduling",
        "bipartite_vertex_cover",
        "weighted_exclusion",
        "parallel_workflow_cover",
        "binary_clause_logic",
        "temporal_clause_logic",
    ],
)
def test_all_l3_adapt_exemplars_hygiene_three_paragraphs_and_zero_findings(theory_name: str) -> None:
    from prose.adapt_prompts import load_adapt_exemplar

    union_patterns = _all_union_leak_patterns()
    exemplar = load_adapt_exemplar(theory_name)
    assert exemplar.isascii(), f"{theory_name} exemplar must be pure ASCII"
    paragraphs = [p for p in exemplar.split("\n\n") if p.strip()]
    assert len(paragraphs) == 3, (
        f"{theory_name} exemplar must have exactly 3 paragraphs, found {len(paragraphs)}"
    )
    findings = prose_checks.check(exemplar, constraint_leak_patterns=union_patterns)
    assert findings == [], f"{theory_name} exemplar failed prose_checks: {findings}"
    prompt_file = (
        Path(__file__).resolve().parents[2]
        / "prose"
        / "prompts"
        / theory_name
        / "adapt_exemplar.txt"
    )
    assert prompt_file.is_file()
