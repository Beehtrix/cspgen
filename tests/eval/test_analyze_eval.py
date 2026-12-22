"""Tests for coupled twin-pair metrics, live concurrency, and cspgen analyze-eval."""

from __future__ import annotations

import json
import math
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from scripts.eval.analyze_eval import (
    _mcnemar_exact_p,
    analyze_eval_reports,
    build_parser,
    render_markdown_analysis,
)
from scripts.eval.analyze_eval import main as analyze_main
from scripts.eval.run_receiver_pilot import (
    EvalItem,
    TrialRecord,
    _wilson_ci,
    compute_paired_metrics,
    compute_pilot_summary,
    load_eval_item,
    render_markdown_report,
    run_pilot,
)
from scripts.eval.run_receiver_pilot import build_parser as pilot_build_parser
from scripts.eval.run_receiver_pilot import main as pilot_main

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _write_synthetic_pilot_reports(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Create coupled synthetic explicit/latent/oracle pilot reports for forensics tests."""
    # 6 twin pairs (12 trials) covering linear_2 and chain_deep motifs.
    # Explicit outcomes: 6/12 pass (50%), both_pass=2, sat_only=1, unsat_only=1, both_fail=2.
    # Explicit failures (6): 2 sat_mismatch, 1 witness_rejected, 3 unit_failed (u1, u2, u3+).
    explicit_trials = [
        # pair 1: both_pass (linear_2)
        _make_trial_dict(
            "p1_sat", kind="macro_dag", theory="macro_dag", pair_id="p1", motif="linear_2",
            expected_sat=True, predicted_sat=True, passed=True,
            latency_s=0.4, total_tokens=120, cost_usd=0.001,
        ),
        _make_trial_dict(
            "p1_unsat", kind="macro_dag", theory="macro_dag", pair_id="p1", motif="linear_2",
            expected_sat=False, predicted_sat=False, passed=True,
            latency_s=0.5, total_tokens=130, cost_usd=0.001,
        ),
        # pair 2: both_pass (single_theory)
        _make_trial_dict(
            "p2_sat", kind="single_theory", theory="step_precedence", pair_id="p2",
            expected_sat=True, predicted_sat=True, passed=True,
            latency_s=0.3, total_tokens=100, cost_usd=0.0008,
        ),
        _make_trial_dict(
            "p2_unsat", kind="single_theory", theory="step_precedence", pair_id="p2",
            expected_sat=False, predicted_sat=False, passed=True,
            latency_s=0.35, total_tokens=110, cost_usd=0.0008,
        ),
        # pair 3: sat_only (linear_2; UNSAT fails with sat_mismatch)
        _make_trial_dict(
            "p3_sat", kind="macro_dag", theory="macro_dag", pair_id="p3", motif="linear_2",
            expected_sat=True, predicted_sat=True, passed=True,
            latency_s=0.6, total_tokens=140, cost_usd=0.0012,
        ),
        _make_trial_dict(
            "p3_unsat", kind="macro_dag", theory="macro_dag", pair_id="p3", motif="linear_2",
            expected_sat=False, predicted_sat=True, passed=False, reason="sat_mismatch",
            latency_s=0.7, total_tokens=150, cost_usd=0.0012,
        ),
        # pair 4: unsat_only (single_theory; SAT fails with witness_rejected)
        _make_trial_dict(
            "p4_sat", kind="single_theory", theory="pair_exclusion", pair_id="p4",
            expected_sat=True, predicted_sat=True, passed=False, reason="witness_rejected",
            latency_s=0.55, total_tokens=135, cost_usd=0.001,
        ),
        _make_trial_dict(
            "p4_unsat", kind="single_theory", theory="pair_exclusion", pair_id="p4",
            expected_sat=False, predicted_sat=False, passed=True,
            latency_s=0.45, total_tokens=125, cost_usd=0.001,
        ),
        # pair 5: both_fail (chain_deep; u1 and u2 unit failures)
        _make_trial_dict(
            "p5_sat", kind="macro_dag", theory="macro_dag", pair_id="p5", motif="chain_deep",
            expected_sat=True, predicted_sat=True, passed=False, reason="unit_failed:u1:T1.2",
            unit_theories={"u1": "T1.2", "u2": "T2.1", "u3": "T2.2a"},
            unit_results={"u1": False, "u2": True, "u3": True},
            latency_s=0.8, total_tokens=200, cost_usd=0.002,
        ),
        _make_trial_dict(
            "p5_unsat", kind="macro_dag", theory="macro_dag", pair_id="p5", motif="chain_deep",
            expected_sat=False, predicted_sat=True, passed=False, reason="unit_failed:u2:T2.1",
            unit_theories={"u1": "T1.2", "u2": "T2.1", "u3": "T2.2a"},
            unit_results={"u1": True, "u2": False, "u3": True},
            latency_s=0.9, total_tokens=210, cost_usd=0.002,
        ),
        # pair 6: both_fail (chain_deep; u3+ unit failure and sat_mismatch)
        _make_trial_dict(
            "p6_sat", kind="macro_dag", theory="macro_dag", pair_id="p6", motif="chain_deep",
            expected_sat=True, predicted_sat=True, passed=False, reason="unit_failed:u3:T2.2a",
            unit_theories={"u1": "T1.2", "u2": "T2.1", "u3": "T2.2a"},
            unit_results={"u1": True, "u2": True, "u3": False},
            latency_s=1.0, total_tokens=220, cost_usd=0.0022,
        ),
        _make_trial_dict(
            "p6_unsat", kind="macro_dag", theory="macro_dag", pair_id="p6", motif="chain_deep",
            expected_sat=False, predicted_sat=True, passed=False, reason="sat_mismatch",
            latency_s=0.85, total_tokens=190, cost_usd=0.0018,
        ),
    ]

    # Latent outcomes: 4/12 pass (delta = -2/12 vs explicit).
    latent_trials = [dict(t) for t in explicit_trials]
    latent_trials[1] = {**latent_trials[1], "predicted_sat": True, "passed": False, "reason": "sat_mismatch"}
    latent_trials[4] = {**latent_trials[4], "predicted_sat": False, "passed": False, "reason": "sat_mismatch"}

    # Oracle outcomes: 12/12 pass, zero cost.
    oracle_trials = [
        {
            **t,
            "predicted_sat": t["expected_sat"],
            "passed": True,
            "reason": None,
            "unit_results": {k: True for k in t["unit_theories"]},
            "cost_usd": 0.0,
            "total_tokens": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "latency_s": 0.01,
        }
        for t in explicit_trials
    ]

    exp_path = _write_report(
        tmp_path / "report_l2_explicit.json",
        explicit_trials,
        bridge_mode="explicit",
    )
    lat_path = _write_report(
        tmp_path / "report_l2_latent.json",
        latent_trials,
        bridge_mode="latent",
    )
    ora_path = _write_report(
        tmp_path / "oracle_l2_explicit.json",
        oracle_trials,
        model="oracle",
        bridge_mode="explicit",
        oracle=True,
    )
    return exp_path, lat_path, ora_path


def _make_trial_dict(
    item_id: str,
    *,
    kind: str = "single_theory",
    theory: str = "step_precedence",
    level: int = 2,
    expected_sat: bool = True,
    predicted_sat: bool | None = True,
    passed: bool = True,
    reason: str | None = None,
    unit_theories: dict[str, str] | None = None,
    unit_results: dict[str, bool] | None = None,
    total_tokens: int = 100,
    cost_usd: float = 0.001,
    latency_s: float = 0.5,
    unsat_cert_status: str | None = None,
    pair_id: str | None = None,
    motif: str | None = None,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "item_id": item_id,
        "kind": kind,
        "theory": theory,
        "level": level,
        "model": "mock/model",
        "expected_sat": expected_sat,
        "predicted_sat": predicted_sat,
        "passed": passed,
        "reason": reason,
        "unit_theories": unit_theories or {},
        "unit_results": unit_results or {},
        "prompt_tokens": total_tokens // 2,
        "completion_tokens": total_tokens - (total_tokens // 2),
        "total_tokens": total_tokens,
        "cost_usd": cost_usd,
        "latency_s": latency_s,
    }
    if unsat_cert_status is not None:
        out["unsat_cert_status"] = unsat_cert_status
    if pair_id is not None:
        out["pair_id"] = pair_id
    if motif is not None:
        out["motif"] = motif
    return out


def _write_report(
    path: Path,
    trials: list[dict[str, Any]],
    *,
    model: str = "mock/model",
    bridge_mode: str | None = "explicit",
    oracle: bool = False,
    require_unsat_cert: bool = False,
) -> Path:
    payload = {
        "schema_version": "1",
        "generated_at": "2026-12-06T00:00:00+00:00",
        "model": model,
        "oracle": oracle,
        "bridge_mode": bridge_mode,
        "require_unsat_cert": require_unsat_cert,
        "summary": {},
        "trials": trials,
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def test_single_report_forensics_on_synthetic_pilot_reports(tmp_path: Path) -> None:
    exp_report, lat_report, _ = _write_synthetic_pilot_reports(tmp_path)
    exp_analysis = analyze_eval_reports([exp_report], bootstrap_samples=200, seed=0)
    assert exp_analysis["report_count"] == 1
    assert exp_analysis["primary"]["label"] == "report_l2_explicit"
    assert exp_analysis["overall"]["total_trials"] == 12
    assert exp_analysis["overall"]["passed_trials"] == 6
    assert exp_analysis["overall"]["pass_rate"] == pytest.approx(0.5)
    assert exp_analysis["overall"]["pass_rate_ci95"] == _wilson_ci(6, 12)

    paired = exp_analysis["paired"]
    assert paired["pair_count"] == 6
    assert paired["sat_total"] == 6
    assert paired["unsat_total"] == 6
    assert (
        paired["both_pass"] + paired["sat_only"] + paired["unsat_only"] + paired["both_fail"]
        == 6
    )
    assert paired["both_pass"] == 2
    assert paired["sat_only"] == 1
    assert paired["unsat_only"] == 1
    assert paired["both_fail"] == 2
    assert paired["pair_accuracy"] == pytest.approx(2 / 6)
    assert paired["false_sat_count"] == 3
    assert paired["false_sat_rate"] == pytest.approx(3 / 6)
    assert paired["false_unsat_count"] == 0
    assert paired["false_unsat_rate"] == pytest.approx(0.0)
    assert paired["cert_gaming_count"] == 0
    assert paired["cert_gaming_delta"] == pytest.approx(0.0)

    tax = exp_analysis["reason_taxonomy"]
    assert sum(tax.values()) == exp_analysis["failed_trials"] == 6
    assert tax["sat_mismatch"] == 2
    assert tax["witness_rejected"] == 1
    assert tax["unit_failed"] == 3
    assert sum(exp_analysis["by_unit_failed_reason"].values()) == 3
    assert "unit_failed:u1" in exp_analysis["by_unit_failed_reason"]

    hop = exp_analysis["first_failing_hop"]
    assert hop["evaluated_trials"] == 3
    assert hop["u1"] + hop["u2"] + hop["u3+"] + hop["unknown"] == 3
    assert hop["u1"] == 1
    assert hop["u2"] == 1
    assert hop["u3+"] == 1

    assert set(exp_analysis["by_motif"].keys()) == {"chain_deep", "linear_2"}
    lat = exp_analysis["percentiles"]["latency_s"]
    assert lat["count"] == 12
    assert lat["min"] <= lat["p50"] <= lat["p90"] <= lat["p95"] <= lat["max"]

    lat_analysis = analyze_eval_reports([lat_report], bootstrap_samples=200, seed=0)
    assert lat_analysis["overall"]["passed_trials"] == 4
    assert lat_analysis["paired"]["pair_count"] == 6
    assert lat_analysis["reason_taxonomy"]["sat_mismatch"] == 4

    md = render_markdown_analysis(exp_analysis)
    assert "Evaluation Forensics Report" in md
    assert "report_l2_explicit" in md


def test_multi_report_comparison_on_synthetic_explicit_latent_oracle(tmp_path: Path) -> None:
    exp_report, lat_report, ora_report = _write_synthetic_pilot_reports(tmp_path)
    a1 = analyze_eval_reports(
        [exp_report, lat_report, ora_report],
        bootstrap_samples=500,
        seed=42,
    )
    a2 = analyze_eval_reports(
        [exp_report, lat_report, ora_report],
        bootstrap_samples=500,
        seed=42,
    )
    assert a1["report_count"] == 3
    assert len(a1["comparisons"]) == 2
    assert a1["comparisons"][0]["delta_ci95"] == a2["comparisons"][0]["delta_ci95"]

    lat_comp = a1["comparisons"][0]
    assert lat_comp["baseline_label"] == "report_l2_explicit"
    assert lat_comp["candidate_label"] == "report_l2_latent"
    assert lat_comp["aligned_item_count"] == 12
    assert lat_comp["only_in_baseline_count"] == 0
    assert lat_comp["only_in_candidate_count"] == 0
    mc = lat_comp["mcnemar"]
    assert mc["both_pass"] + mc["baseline_only"] + mc["candidate_only"] + mc["both_fail"] == 12
    assert 0.0 <= mc["exact_p_value"] <= 1.0
    assert 0.0 <= mc["asymptotic_p_value"] <= 1.0
    assert lat_comp["accuracy_delta"] == pytest.approx(-2 / 12, abs=1e-6)

    ora_comp = a1["comparisons"][1]
    assert ora_comp["candidate_label"] == "oracle_l2_explicit"
    assert ora_comp["accuracy_delta"] == pytest.approx(0.5)
    assert ora_comp["mcnemar"]["baseline_only"] == 0
    assert ora_comp["mcnemar"]["candidate_only"] == 6

    evl = a1["explicit_vs_latent"]
    assert evl is not None
    assert evl["explicit_label"] == "report_l2_explicit"
    assert evl["latent_label"] == "report_l2_latent"
    assert evl["overall_pass_rate_delta"] == pytest.approx(-2 / 12, abs=1e-6)

    pareto = {row["label"]: row for row in a1["pareto_table"]}
    assert pareto["oracle_l2_explicit"]["pareto_optimal"] is True
    assert pareto["report_l2_explicit"]["pareto_optimal"] is False
    assert pareto["report_l2_latent"]["pareto_optimal"] is False

    md = render_markdown_analysis(a1)
    assert "Baseline vs Candidate Comparisons" in md
    assert "Explicit vs Latent Bridge Summary" in md


def test_paired_metrics_and_cert_gaming_delta_with_synthetic_fixtures() -> None:
    trials = [
        # Pair 1 via explicit pair_id: both pass
        _make_trial_dict("custom_a", pair_id="p1", expected_sat=True, predicted_sat=True, passed=True),
        _make_trial_dict("custom_b", pair_id="p1", expected_sat=False, predicted_sat=False, passed=True),
        # Pair 2 via _sat/_unsat suffix: SAT passes, UNSAT fails due to cert gaming
        _make_trial_dict("item2_sat", expected_sat=True, predicted_sat=True, passed=True),
        _make_trial_dict(
            "item2_unsat",
            expected_sat=False,
            predicted_sat=False,
            passed=False,
            reason="missing_unsat_certificate",
            unsat_cert_status="failed",
        ),
        # Pair 3: false UNSAT on SAT, false SAT on UNSAT
        _make_trial_dict(
            "item3_sat",
            expected_sat=True,
            predicted_sat=False,
            passed=False,
            reason="sat_mismatch",
        ),
        _make_trial_dict(
            "item3_unsat",
            expected_sat=False,
            predicted_sat=True,
            passed=False,
            reason="sat_mismatch",
        ),
        # Pair 4: SAT fails witness, UNSAT passes
        _make_trial_dict(
            "item4_sat",
            expected_sat=True,
            predicted_sat=True,
            passed=False,
            reason="witness_rejected",
        ),
        _make_trial_dict(
            "item4_unsat",
            expected_sat=False,
            predicted_sat=False,
            passed=True,
        ),
        # Pair 5 (MacroDAG): SAT passes, UNSAT fails missing_upstream_unit_witnesses (no unsat_cert_status)
        _make_trial_dict(
            "dag5_sat",
            kind="macro_dag",
            theory="macro_dag",
            expected_sat=True,
            predicted_sat=True,
            passed=True,
        ),
        _make_trial_dict(
            "dag5_unsat",
            kind="macro_dag",
            theory="macro_dag",
            expected_sat=False,
            predicted_sat=False,
            passed=False,
            reason="missing_upstream_unit_witnesses",
        ),
        # Unpaired singleton: excluded from pair_count, included in sat_total/false_unsat_count
        _make_trial_dict(
            "singleton_sat",
            expected_sat=True,
            predicted_sat=False,
            passed=False,
            reason="sat_mismatch",
        ),
    ]
    paired = compute_paired_metrics(trials)
    assert paired["pair_count"] == 5
    assert paired["both_pass"] == 1
    assert paired["sat_only"] == 2
    assert paired["unsat_only"] == 1
    assert paired["both_fail"] == 1
    assert paired["pair_accuracy"] == pytest.approx(0.2)
    assert paired["pair_accuracy_ci95"] == _wilson_ci(1, 5)
    assert paired["sat_total"] == 6
    assert paired["unsat_total"] == 5
    assert paired["false_sat_count"] == 1
    assert paired["false_sat_rate"] == pytest.approx(0.2)
    assert paired["false_unsat_count"] == 2
    assert paired["false_unsat_rate"] == pytest.approx(2 / 6)
    assert paired["cert_gaming_count"] == 2
    assert paired["cert_gaming_delta"] == pytest.approx(0.4)

    # Check TrialRecord compatibility + render_markdown_report Twin-Pair section
    rec_trials = [
        TrialRecord(
            item_id="t_sat", kind="single_theory", theory="step_precedence", level=2,
            model="m", expected_sat=True, predicted_sat=True, passed=True,
            reason=None, unit_theories={}, unit_results={},
        ),
        TrialRecord(
            item_id="t_unsat", kind="single_theory", theory="step_precedence", level=2,
            model="m", expected_sat=False, predicted_sat=False, passed=False,
            reason="wrong_unsat_unit", unit_theories={}, unit_results={},
            unsat_cert_status="failed",
        ),
    ]
    summary = compute_pilot_summary(rec_trials)
    assert summary["paired"]["pair_count"] == 1
    assert summary["paired"]["cert_gaming_delta"] == pytest.approx(1.0)
    md = render_markdown_report({
        "model": "m",
        "oracle": False,
        "generated_at": "2026-12-06T00:00:00Z",
        "summary": summary,
    })
    assert "## Twin-Pair Metrics" in md


def test_synthetic_mcnemar_first_hop_taxonomy_and_pareto(tmp_path: Path) -> None:
    # 8 aligned items: a=1, b=0, c=6, d=1 -> exact_p = 2 * C(6,0) / 2^6 = 2/64 = 0.03125
    base_trials = [
        _make_trial_dict("x0", passed=True, total_tokens=200, cost_usd=0.002),
        _make_trial_dict("x1", passed=False, reason="parse_error", total_tokens=200, cost_usd=0.002),
        _make_trial_dict("x2", passed=False, reason="sat_mismatch", total_tokens=200, cost_usd=0.002),
        _make_trial_dict("x3", passed=False, reason="missing_key:Order", total_tokens=200, cost_usd=0.002),
        _make_trial_dict("x4", passed=False, reason="missing_response", total_tokens=200, cost_usd=0.002),
        _make_trial_dict("x5", passed=False, reason="receiver_error: timeout", total_tokens=200, cost_usd=0.002),
        _make_trial_dict("x6", passed=False, reason="weird_unknown_reason", total_tokens=200, cost_usd=0.002),
        _make_trial_dict(
            "x7",
            kind="macro_dag",
            theory="macro_dag",
            passed=False,
            reason="unit_failed:u10:T2.1:witness_rejected",
            unit_theories={"u1:T1.1": "bipartite_vertex_cover", "u2:T1.2": "pair_exclusion", "u10:T2.1": "step_precedence"},
            unit_results={"u10:T2.1": False, "u2:T1.2": True, "u1:T1.1": True},
            total_tokens=200,
            cost_usd=0.002,
        ),
        _make_trial_dict(
            "only_base_dag",
            kind="macro_dag",
            theory="macro_dag",
            passed=False,
            reason="unit_unsat_cert_failed:u2:T2.1:bad",
            unit_theories={"u1:T1.1": "bipartite_vertex_cover", "u2:T2.1": "step_precedence"},
            unit_results={"u1:T1.1": True, "u2:T2.1": True},
            unsat_cert_status="failed",
            total_tokens=200,
            cost_usd=0.002,
        ),
    ]
    cand_trials = [
        _make_trial_dict("x0", passed=True, total_tokens=300, cost_usd=0.003),
        _make_trial_dict("x1", passed=True, total_tokens=300, cost_usd=0.003),
        _make_trial_dict("x2", passed=True, total_tokens=300, cost_usd=0.003),
        _make_trial_dict("x3", passed=True, total_tokens=300, cost_usd=0.003),
        _make_trial_dict("x4", passed=True, total_tokens=300, cost_usd=0.003),
        _make_trial_dict("x5", passed=True, total_tokens=300, cost_usd=0.003),
        _make_trial_dict("x6", passed=True, total_tokens=300, cost_usd=0.003),
        _make_trial_dict(
            "x7",
            kind="macro_dag",
            theory="macro_dag",
            passed=False,
            reason="unit_failed:u1:T1.1:witness_rejected",
            unit_theories={"u1:T1.1": "bipartite_vertex_cover", "u2:T1.2": "pair_exclusion"},
            unit_results={"u1:T1.1": False, "u2:T1.2": True},
            total_tokens=300,
            cost_usd=0.003,
        ),
    ]
    # Dominated report: lower pass_rate than cand, higher cost/tokens than both
    dom_trials = [
        _make_trial_dict(f"x{i}", passed=(i == 0), reason=None if i == 0 else "sat_mismatch", total_tokens=500, cost_usd=0.01)
        for i in range(8)
    ]

    p_base = _write_report(tmp_path / "base.json", base_trials, bridge_mode="explicit")
    p_cand = _write_report(tmp_path / "cand.json", cand_trials, bridge_mode="latent")
    p_dom = _write_report(tmp_path / "dom.json", dom_trials, bridge_mode="explicit")

    res = analyze_eval_reports([p_base, p_cand, p_dom], bootstrap_samples=400, seed=123)
    base_tax = res["reports"][0]["reason_taxonomy"]
    assert base_tax == {
        "parse_error": 1,
        "sat_mismatch": 1,
        "witness_rejected": 1,
        "unsat_cert_rejected": 1,
        "unit_failed": 1,
        "missing_response": 1,
        "receiver_error": 1,
        "other": 1,
    }
    base_hop = res["reports"][0]["first_failing_hop"]
    assert base_hop["u1"] == 0
    assert base_hop["u2"] == 1
    assert base_hop["u3+"] == 1
    assert base_hop["by_unit_id"] == {"u10:T2.1": 1, "u2:T2.1": 1}

    comp = res["comparisons"][0]
    assert comp["aligned_item_count"] == 8
    assert comp["only_in_baseline_count"] == 1
    assert comp["only_in_candidate_count"] == 0
    mc = comp["mcnemar"]
    assert mc["both_pass"] == 1
    assert mc["baseline_only"] == 0
    assert mc["candidate_only"] == 6
    assert mc["both_fail"] == 1
    assert mc["exact_p_value"] == pytest.approx(2.0 / 64.0)
    expected_chi2 = ((6 - 1) ** 2) / 6.0
    assert mc["asymptotic_chi2"] == pytest.approx(expected_chi2)
    assert mc["asymptotic_p_value"] == pytest.approx(math.erfc(math.sqrt(expected_chi2 / 2.0)))

    pareto = {r["label"]: r["pareto_optimal"] for r in res["pareto_table"]}
    assert pareto == {"base": True, "cand": True, "dom": False}


def test_run_pilot_concurrency_preserves_order_and_validates(tmp_path: Path) -> None:
    items: list[EvalItem] = []
    for i in range(4):
        spec_path = tmp_path / f"step_{i}.json"
        spec_path.write_text(
            json.dumps({
                "theory": "step_precedence",
                "entities": [f"A{i}", f"B{i}", f"C{i}"],
                "dependencies": [[f"A{i}", f"B{i}"], [f"B{i}", f"C{i}"]],
            }),
            encoding="utf-8",
        )
        items.append(load_eval_item(spec_path, level=0))

    def fake_call(
        prompt: str,
        model: str,
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ) -> tuple[str, int, int, int, int, float, float, str | None]:
        # Reverse sleep durations so later items finish earlier without index sorting
        idx = next(i for i in range(4) if f"A{i}" in prompt)
        time.sleep(0.03 * (4 - idx))
        if idx == 2:
            return ('{"sat": true, "witness": {"Order": ["C2", "B2", "A2"]}}', 10, 5, 15, 0, 0.001, 0.01, "stop")
        return (
            json.dumps({"sat": True, "witness": {"Order": [f"A{idx}", f"B{idx}", f"C{idx}"]}}),
            10,
            5,
            15,
            0,
            0.001,
            0.01,
            "stop",
        )

    with patch("scripts.eval.run_receiver_pilot.call_receiver_model", side_effect=fake_call):
        report = run_pilot(items, model="mock/concurrent", concurrency=4)

    assert [tr["item_id"] for tr in report["trials"]] == ["step_0", "step_1", "step_2", "step_3"]
    assert [tr["passed"] for tr in report["trials"]] == [True, True, False, True]
    assert report["summary"]["overall"]["passed_trials"] == 3

    for bad_conc in (0, -2, True):
        with pytest.raises(ValueError, match="concurrency"):
            run_pilot(items, model="mock/bad", concurrency=bad_conc)

    assert pilot_main(["--canonical-suite", "--oracle", "--concurrency", "0"]) == 1
    assert pilot_build_parser().parse_args(["--canonical-suite", "--oracle", "--concurrency", "4"]).concurrency == 4


def test_analyze_eval_cli_and_validation(tmp_path: Path) -> None:
    exp_report, lat_report, _ = _write_synthetic_pilot_reports(tmp_path)
    out_json = tmp_path / "analysis.json"
    out_md = tmp_path / "analysis.md"

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "cspgen",
            "analyze-eval",
            str(exp_report),
            str(lat_report),
            "--bootstrap-samples",
            "100",
            "--seed",
            "7",
            "--json",
            "--output",
            str(out_json),
            "--markdown-output",
            str(out_md),
        ],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    stdout_data = json.loads(proc.stdout)
    file_data = json.loads(out_json.read_text(encoding="utf-8"))
    assert stdout_data == file_data
    assert stdout_data["report_count"] == 2
    assert out_md.is_file()
    assert "Evaluation Forensics Report" in out_md.read_text(encoding="utf-8")

    assert analyze_main([str(exp_report), "--bootstrap-samples", "0"]) == 1
    assert build_parser().parse_args([str(exp_report), "--seed", "5"]).seed == 5


def test_analyze_eval_edge_cases_disjoint_large_n_empty_pareto_and_errors(tmp_path: Path) -> None:
    # 1. Disjoint item_ids across two reports + invalid_unit_witnesses_type without unsat_cert_status
    r1 = _write_report(
        tmp_path / "r1.json",
        [
            _make_trial_dict(
                "alpha_unsat",
                expected_sat=False,
                predicted_sat=False,
                passed=False,
                reason="invalid_unit_witnesses_type",
            ),
        ],
    )
    r2 = _write_report(
        tmp_path / "r2.json",
        [
            _make_trial_dict("beta_sat", expected_sat=True, predicted_sat=True, passed=True),
        ],
    )
    r_empty = _write_report(tmp_path / "empty.json", [])

    disjoint = analyze_eval_reports([r1, r2, r_empty], bootstrap_samples=100, seed=0)
    assert disjoint["reports"][0]["reason_taxonomy"]["unsat_cert_rejected"] == 1
    comp = disjoint["comparisons"][0]
    assert comp["aligned_item_count"] == 0
    assert comp["only_in_baseline_count"] == 1
    assert comp["only_in_candidate_count"] == 1
    assert comp["aligned_accuracy_delta"] is None
    assert comp["delta_ci95"] is None
    assert comp["mcnemar"]["exact_p_value"] == 1.0

    # Markdown rendering must handle None aligned_accuracy_delta / delta_ci95 cleanly
    md = render_markdown_analysis(disjoint)
    assert "Aligned Delta" in md
    assert "n/a" in md

    # Empty report must never be marked pareto_optimal
    pareto = {row["label"]: row["pareto_optimal"] for row in disjoint["pareto_table"]}
    assert pareto["empty"] is False
    assert pareto["r2"] is True

    # 2. Large-n log-gamma branch in _mcnemar_exact_p (n = b + c > 1000)
    p_asym = _mcnemar_exact_p(600, 500)
    assert 0.0 < p_asym < 0.01
    assert _mcnemar_exact_p(501, 501) == 1.0

    # 3. Multi-level pairing guard: same stem at level=0 vs level=2 must NOT pair
    multi_lvl = compute_paired_metrics([
        _make_trial_dict("same_stem_sat", level=0, expected_sat=True, predicted_sat=True, passed=True),
        _make_trial_dict("same_stem_unsat", level=2, expected_sat=False, predicted_sat=False, passed=True),
    ])
    assert multi_lvl["pair_count"] == 0
    assert multi_lvl["pair_accuracy"] is None

    # 4. Non-boolean expected_sat raises ValueError / CLI exits 1
    bad_expected = _write_report(
        tmp_path / "bad_expected.json",
        [{"item_id": "x", "kind": "single_theory", "theory": "step_precedence", "level": 0, "passed": True}],
    )
    with pytest.raises(ValueError, match="expected_sat"):
        analyze_eval_reports([bad_expected])
    assert analyze_main([str(bad_expected)]) == 1

    # 5. Missing report file and malformed JSON return exit code 1 via CLI
    missing_path = tmp_path / "does_not_exist.json"
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    assert analyze_main([str(missing_path)]) == 1
    assert analyze_main([str(bad_json)]) == 1
    proc_missing = subprocess.run(
        [sys.executable, "-m", "cspgen", "analyze-eval", str(missing_path)],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert proc_missing.returncode == 1
