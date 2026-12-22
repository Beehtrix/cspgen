"""
Adversarial verification tests for forced-variable uniqueness in T3.1 & T3.2 verifiers.

Covers R4 [internal-invariants], R7 [boundary-validation], P5 [candidate-contract],
and P6 [solver-consensus]:
- Verifiers (both certifying_verifier.verify_candidate and verifier.verify) re-verify
  forced-variable uniqueness in the implication graph whenever
  uniqueness_by == "generator_admission".
- Tampered SAT specs with free variables, unanchored cycles, partial non-unit forcing,
  or dropped forcing clauses are rejected even when Model/true_count/sat_certificate
  satisfy all remaining clauses (and even when Model is omitted with require_cert=False).
- Backwards compatibility: non-unique SAT specs without uniqueness_by="generator_admission"
  remain accepted.
- Seeded random brute-force exact model-count cross-checks confirm exactness
  (accepted iff model_count == 1) across both theories.
"""

from __future__ import annotations

import copy
import itertools
import random
from typing import Any

from generators.binary_clause_logic.backward_synthesizer import (
    synthesize as synthesize_binary,
)
from generators.temporal_clause_logic.backward_synthesizer import (
    synthesize_pair as synthesize_temporal_pair,
)
from theories.binary_clause_logic.certifying_verifier import (
    verify_candidate as binary_verify_candidate,
)
from theories.binary_clause_logic.solver import BinaryClauseLogicTheory
from theories.binary_clause_logic.verifier import verify as binary_verify
from theories.temporal_clause_logic.certifying_verifier import (
    verify_candidate as temporal_verify_candidate,
)
from theories.temporal_clause_logic.solver import TemporalClauseLogicTheory
from theories.temporal_clause_logic.verifier import verify as temporal_verify

_BINARY_THEORY = BinaryClauseLogicTheory()
_TEMPORAL_THEORY = TemporalClauseLogicTheory()


def _lit(var: str, *, negated: bool = False, step: int | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {"var": var, "negated": negated}
    if step is not None:
        out["step"] = step
    return out


def _assert_clause(var: str, *, negated: bool = False, step: int | None = None) -> dict[str, Any]:
    return {"type": "assertion", "lit": _lit(var, negated=negated, step=step)}


def _imp_clause(ante: dict[str, Any], cons: dict[str, Any]) -> dict[str, Any]:
    return {"type": "implication", "ante": ante, "cons": cons}


def _disj_clause(lit0: dict[str, Any], lit1: dict[str, Any]) -> dict[str, Any]:
    return {"type": "disjunction", "literals": [lit0, lit1]}


def _certify_binary(
    spec: dict[str, Any],
    *,
    uniqueness_by: str | None = "generator_admission",
    omit_uniqueness_by: bool = False,
) -> dict[str, Any]:
    res = _BINARY_THEORY.solve(spec)
    assert res.sat is True
    cert = {**copy.deepcopy(spec), "sat": True, **copy.deepcopy(res.formal_record)}
    if omit_uniqueness_by:
        cert.pop("uniqueness_by", None)
    else:
        cert["uniqueness_by"] = uniqueness_by
    return cert


def _bare_binary(spec: dict[str, Any], *, uniqueness_by: str | None) -> dict[str, Any]:
    bare = copy.deepcopy(spec)
    bare["sat"] = True
    bare["Model"] = None
    bare["true_count"] = None
    bare["sat_certificate"] = None
    bare["uniqueness_by"] = uniqueness_by
    return bare


def _certify_temporal(
    spec: dict[str, Any],
    *,
    uniqueness_by: str | None = "generator_admission",
    omit_uniqueness_by: bool = False,
) -> dict[str, Any]:
    res = _TEMPORAL_THEORY.solve(spec)
    assert res.sat is True
    cert = {**copy.deepcopy(spec), "sat": True, **copy.deepcopy(res.formal_record)}
    if omit_uniqueness_by:
        cert.pop("uniqueness_by", None)
    else:
        cert["uniqueness_by"] = uniqueness_by
    return cert


def _bare_temporal(spec: dict[str, Any], *, uniqueness_by: str | None) -> dict[str, Any]:
    bare = copy.deepcopy(spec)
    bare["sat"] = True
    bare["Model"] = None
    bare["true_count"] = None
    bare["sat_certificate"] = None
    bare["uniqueness_by"] = uniqueness_by
    return bare


def _eval_binary_lit(lit: dict[str, Any], assign: dict[str, bool]) -> bool:
    return assign[lit["var"]] != lit["negated"]


def _binary_clause_sat(clause: dict[str, Any], assign: dict[str, bool]) -> bool:
    ctype = clause["type"]
    if ctype == "assertion":
        return _eval_binary_lit(clause["lit"], assign)
    if ctype == "implication":
        return (not _eval_binary_lit(clause["ante"], assign)) or _eval_binary_lit(
            clause["cons"], assign
        )
    l0, l1 = clause["literals"]
    return _eval_binary_lit(l0, assign) or _eval_binary_lit(l1, assign)


def _count_binary_models(spec: dict[str, Any]) -> int:
    props: list[str] = spec["propositions"]
    clauses: list[dict[str, Any]] = spec["clauses"]
    count = 0
    for bits in itertools.product((False, True), repeat=len(props)):
        assign = dict(zip(props, bits, strict=True))
        if all(_binary_clause_sat(c, assign) for c in clauses):
            count += 1
    return count


def _eval_temporal_lit(
    lit: dict[str, Any], step: int, assign: dict[str, list[bool]]
) -> bool:
    return assign[lit["var"]][step] != lit["negated"]


def _temporal_clause_sat(
    clause: dict[str, Any], horizon: int, assign: dict[str, list[bool]]
) -> bool:
    ctype = clause["type"]
    if ctype == "assertion":
        lit = clause["lit"]
        if "step" in lit:
            return _eval_temporal_lit(lit, lit["step"], assign)
        return all(_eval_temporal_lit(lit, t, assign) for t in range(horizon + 1))
    if ctype == "implication":
        ante, cons = clause["ante"], clause["cons"]
        if "step" in ante:
            return (not _eval_temporal_lit(ante, ante["step"], assign)) or _eval_temporal_lit(
                cons, cons["step"], assign
            )
        return all(
            (not _eval_temporal_lit(ante, t, assign)) or _eval_temporal_lit(cons, t, assign)
            for t in range(horizon + 1)
        )
    l0, l1 = clause["literals"]
    if "step" in l0:
        return _eval_temporal_lit(l0, l0["step"], assign) or _eval_temporal_lit(
            l1, l1["step"], assign
        )
    return all(
        _eval_temporal_lit(l0, t, assign) or _eval_temporal_lit(l1, t, assign)
        for t in range(horizon + 1)
    )


def _count_temporal_models(spec: dict[str, Any]) -> int:
    props: list[str] = spec["propositions"]
    horizon: int = spec["horizon"]
    clauses: list[dict[str, Any]] = spec["clauses"]
    steps = horizon + 1
    count = 0
    for bits in itertools.product((False, True), repeat=len(props) * steps):
        assign = {
            p: list(bits[idx * steps : (idx + 1) * steps])
            for idx, p in enumerate(props)
        }
        if all(_temporal_clause_sat(c, horizon, assign) for c in clauses):
            count += 1
    return count


def _assert_binary_rejected(
    cert: dict[str, Any],
    *,
    required_substrings: tuple[str, ...] = (),
    forbidden_substrings: tuple[str, ...] = (),
) -> None:
    ok, reason = binary_verify_candidate(cert)
    assert ok is False
    assert "generator_admission" in reason
    for sub in required_substrings:
        assert sub in reason
    for sub in forbidden_substrings:
        assert sub not in reason
    assert binary_verify(cert, require_cert=True) is False
    assert binary_verify(cert, require_cert=False) is False


def _assert_temporal_rejected(
    cert: dict[str, Any],
    *,
    required_substrings: tuple[str, ...] = (),
    forbidden_substrings: tuple[str, ...] = (),
) -> None:
    ok, reason = temporal_verify_candidate(cert)
    assert ok is False
    assert "generator_admission" in reason
    for sub in required_substrings:
        assert sub in reason
    for sub in forbidden_substrings:
        assert sub not in reason
    assert temporal_verify(cert, require_cert=True) is False
    assert temporal_verify(cert, require_cert=False) is False


# ---------------------------------------------------------------------------
# T3.1 (binary_clause_logic) adversarial & boundary cases
# ---------------------------------------------------------------------------


def test_binary_rejects_isolated_free_var_and_bare_tampered_spec() -> None:
    # P5 [candidate-contract] / P6 [solver-consensus]: isolated free var 'b'
    spec = {
        "theory": "binary_clause_logic",
        "propositions": ["a", "b"],
        "clauses": [_assert_clause("a", negated=False)],
    }
    cert = _certify_binary(spec, uniqueness_by="generator_admission")
    _assert_binary_rejected(cert, required_substrings=("'b'",), forbidden_substrings=("'a'",))

    bare = _bare_binary(spec, uniqueness_by="generator_admission")
    assert binary_verify(bare, require_cert=False) is False
    assert binary_verify(bare, require_cert=True) is False


def test_binary_rejects_unanchored_bi_implication_cycle() -> None:
    # R4 [internal-invariants]: a <-> b leaves both variables free
    spec = {
        "theory": "binary_clause_logic",
        "propositions": ["a", "b"],
        "clauses": [
            _imp_clause(_lit("a"), _lit("b")),
            _imp_clause(_lit("b"), _lit("a")),
        ],
    }
    cert = _certify_binary(spec, uniqueness_by="generator_admission")
    _assert_binary_rejected(cert, required_substrings=("'a'", "'b'"))


def test_binary_rejects_partial_non_unit_forcing_and_accepts_full_forcing() -> None:
    # (x \/ y) /\ (x \/ ~y) forces x=True via non-unit paths, leaves y free
    partial_spec = {
        "theory": "binary_clause_logic",
        "propositions": ["x", "y"],
        "clauses": [
            _disj_clause(_lit("x"), _lit("y")),
            _disj_clause(_lit("x"), _lit("y", negated=True)),
        ],
    }
    partial_cert = _certify_binary(partial_spec, uniqueness_by="generator_admission")
    _assert_binary_rejected(
        partial_cert,
        required_substrings=("'y'",),
        forbidden_substrings=("'x'",),
    )

    # Adding (x -> y) forces y=True via multi-hop path ~y -> x -> y
    forced_spec = {
        "theory": "binary_clause_logic",
        "propositions": ["x", "y"],
        "clauses": [
            *partial_spec["clauses"],
            _imp_clause(_lit("x"), _lit("y")),
        ],
    }
    forced_cert = _certify_binary(forced_spec, uniqueness_by="generator_admission")
    assert binary_verify_candidate(forced_cert) == (True, "")
    assert binary_verify(forced_cert, require_cert=True) is True


def test_binary_rejects_synthesized_spec_with_dropped_forcing_clause() -> None:
    # P6 [solver-consensus]: dropping a critical forcing clause keeps Model valid
    synthesized = synthesize_binary(n=4, seed=202631)
    assert synthesized is not None
    assert binary_verify_candidate(synthesized) == (True, "")

    tampered_found = False
    for idx in range(len(synthesized["clauses"])):
        candidate = copy.deepcopy(synthesized)
        del candidate["clauses"][idx]
        if _count_binary_models(candidate) > 1:
            _assert_binary_rejected(candidate)
            tampered_found = True
            break
    assert tampered_found is True


def test_binary_backwards_compat_without_generator_admission() -> None:
    # R7 [boundary-validation]: non-unique SAT spec without generator_admission passes
    spec = {
        "theory": "binary_clause_logic",
        "propositions": ["a", "b"],
        "clauses": [_assert_clause("a", negated=False)],
    }
    for cert in (
        _certify_binary(spec, uniqueness_by=None),
        _certify_binary(spec, omit_uniqueness_by=True),
    ):
        assert binary_verify_candidate(cert) == (True, "")
        assert binary_verify(cert, require_cert=True) is True
        assert binary_verify(cert, require_cert=False) is True


def _sample_random_binary_sat_spec(
    rng: random.Random,
    n_props: int,
    n_clauses: int,
) -> dict[str, Any]:
    props = [f"p{i}" for i in range(n_props)]
    planted = {p: rng.choice((False, True)) for p in props}
    clauses: list[dict[str, Any]] = []
    while len(clauses) < n_clauses:
        ctype = rng.choice(("assertion", "implication", "disjunction"))
        if ctype == "assertion":
            p = rng.choice(props)
            clause = _assert_clause(p, negated=not planted[p])
        elif ctype == "implication":
            p1, p2 = rng.sample(props, 2)
            l1 = _lit(p1, negated=rng.choice((False, True)))
            l2 = _lit(p2, negated=rng.choice((False, True)))
            clause = _imp_clause(l1, l2)
        else:
            p1, p2 = rng.sample(props, 2)
            l1 = _lit(p1, negated=rng.choice((False, True)))
            l2 = _lit(p2, negated=rng.choice((False, True)))
            clause = _disj_clause(l1, l2)
        if _binary_clause_sat(clause, planted):
            clauses.append(clause)
    return {
        "theory": "binary_clause_logic",
        "propositions": props,
        "clauses": clauses,
    }


def test_binary_seeded_random_exact_model_count_crosscheck() -> None:
    # R4 [internal-invariants] / P6 [solver-consensus]: exact brute-force cross-check
    rng = random.Random(202631)
    sat_checked = 0
    unique_count = 0
    non_unique_count = 0

    for idx in range(160):
        n_props = rng.randint(2, 5)
        n_clauses = rng.randint(1, n_props) if idx % 2 == 0 else rng.randint(n_props + 1, 3 * n_props)
        spec = _sample_random_binary_sat_spec(rng, n_props, n_clauses)
        model_count = _count_binary_models(spec)
        assert model_count >= 1
        cert = _certify_binary(spec, uniqueness_by="generator_admission")
        is_unique = model_count == 1
        assert binary_verify_candidate(cert)[0] is is_unique
        assert binary_verify(cert, require_cert=True) is is_unique
        sat_checked += 1
        if is_unique:
            unique_count += 1
        else:
            non_unique_count += 1
        if sat_checked >= 80 and unique_count >= 15 and non_unique_count >= 20:
            break

    assert sat_checked >= 60
    assert unique_count >= 10
    assert non_unique_count >= 15


# ---------------------------------------------------------------------------
# T3.2 (temporal_clause_logic) adversarial & boundary cases
# ---------------------------------------------------------------------------


def test_temporal_rejects_single_free_var_step_and_bare_tampered_spec() -> None:
    # P5 [candidate-contract] / P6 [solver-consensus]: ('b', 1) left free
    spec = {
        "theory": "temporal_clause_logic",
        "propositions": ["a", "b"],
        "horizon": 1,
        "clauses": [
            _assert_clause("a", step=0),
            _assert_clause("b", step=0),
            _assert_clause("a", step=1),
        ],
    }
    cert = _certify_temporal(spec, uniqueness_by="generator_admission")
    _assert_temporal_rejected(
        cert,
        required_substrings=("('b', 1)",),
        forbidden_substrings=("('a', 0)", "('b', 0)", "('a', 1)"),
    )

    bare = _bare_temporal(spec, uniqueness_by="generator_admission")
    assert temporal_verify(bare, require_cert=False) is False
    assert temporal_verify(bare, require_cert=True) is False


def test_temporal_rejects_cross_step_unanchored_cycle() -> None:
    # R4 [internal-invariants]: a(0) <-> b(1) unanchored while b(0), a(1) forced
    spec = {
        "theory": "temporal_clause_logic",
        "propositions": ["a", "b"],
        "horizon": 1,
        "clauses": [
            _assert_clause("b", step=0),
            _assert_clause("a", step=1),
            _imp_clause(_lit("a", step=0), _lit("b", step=1)),
            _imp_clause(_lit("b", step=1), _lit("a", step=0)),
        ],
    }
    cert = _certify_temporal(spec, uniqueness_by="generator_admission")
    _assert_temporal_rejected(
        cert,
        required_substrings=("('a', 0)", "('b', 1)"),
        forbidden_substrings=("('b', 0)", "('a', 1)"),
    )


def test_temporal_rejects_step_horizon_boundary_unforced() -> None:
    # R7 [boundary-validation]: step == horizon (step=2) left unforced
    spec = {
        "theory": "temporal_clause_logic",
        "propositions": ["a", "b"],
        "horizon": 2,
        "clauses": [
            _assert_clause("a", step=0),
            _assert_clause("b", step=0),
            _assert_clause("a", step=1),
            _assert_clause("b", step=1),
            _assert_clause("a", step=2),
        ],
    }
    cert = _certify_temporal(spec, uniqueness_by="generator_admission")
    _assert_temporal_rejected(
        cert,
        required_substrings=("('b', 2)",),
        forbidden_substrings=("('a', 2)",),
    )


def test_temporal_accepts_non_unit_cross_step_and_stepless_forcing() -> None:
    # Non-unit cross-step forcing: (a(0) \/ b(1)) /\ (a(0) \/ ~b(1)) /\ (a(0) -> b(1))
    cross_step_spec = {
        "theory": "temporal_clause_logic",
        "propositions": ["a", "b"],
        "horizon": 1,
        "clauses": [
            _assert_clause("b", step=0),
            _assert_clause("a", step=1),
            _disj_clause(_lit("a", step=0), _lit("b", step=1)),
            _disj_clause(_lit("a", step=0), _lit("b", negated=True, step=1)),
            _imp_clause(_lit("a", step=0), _lit("b", step=1)),
        ],
    }
    cross_cert = _certify_temporal(cross_step_spec, uniqueness_by="generator_admission")
    assert temporal_verify_candidate(cross_cert) == (True, "")
    assert temporal_verify(cross_cert, require_cert=True) is True

    # Stepless forcing across horizon=2
    stepless_spec = {
        "theory": "temporal_clause_logic",
        "propositions": ["a", "b"],
        "horizon": 2,
        "clauses": [
            _assert_clause("a"),
            _imp_clause(_lit("a"), _lit("b")),
        ],
    }
    stepless_cert = _certify_temporal(stepless_spec, uniqueness_by="generator_admission")
    assert temporal_verify_candidate(stepless_cert) == (True, "")
    assert temporal_verify(stepless_cert, require_cert=True) is True


def test_temporal_rejects_synthesized_spec_with_dropped_forcing_clause() -> None:
    # P6 [solver-consensus]: dropping a forcing clause from synthesize_pair SAT output
    sat_spec, _unsat_spec = synthesize_temporal_pair(n=3, horizon=1, seed=202632)
    assert temporal_verify_candidate(sat_spec) == (True, "")

    tampered_found = False
    for idx in range(len(sat_spec["clauses"])):
        candidate = copy.deepcopy(sat_spec)
        del candidate["clauses"][idx]
        if _count_temporal_models(candidate) > 1:
            _assert_temporal_rejected(candidate)
            tampered_found = True
            break
    assert tampered_found is True


def test_temporal_backwards_compat_without_generator_admission() -> None:
    # R7 [boundary-validation]: non-unique temporal SAT spec without generator_admission passes
    spec = {
        "theory": "temporal_clause_logic",
        "propositions": ["a", "b"],
        "horizon": 1,
        "clauses": [_assert_clause("a", step=0)],
    }
    for cert in (
        _certify_temporal(spec, uniqueness_by=None),
        _certify_temporal(spec, omit_uniqueness_by=True),
    ):
        assert temporal_verify_candidate(cert) == (True, "")
        assert temporal_verify(cert, require_cert=True) is True
        assert temporal_verify(cert, require_cert=False) is True


def _sample_random_temporal_sat_spec(
    rng: random.Random,
    horizon: int,
    n_clauses: int,
) -> dict[str, Any]:
    props = ["p0", "p1"]
    planted = {p: [rng.choice((False, True)) for _ in range(horizon + 1)] for p in props}
    clauses: list[dict[str, Any]] = []
    while len(clauses) < n_clauses:
        stepless = rng.random() < 0.25
        ctype = rng.choice(("assertion", "implication", "disjunction"))
        if ctype == "assertion":
            p = rng.choice(props)
            step = None if stepless else rng.randint(0, horizon)
            clause = _assert_clause(p, negated=rng.choice((False, True)), step=step)
        else:
            p1, p2 = rng.choice(props), rng.choice(props)
            if p1 == p2 and stepless:
                p2 = "p1" if p1 == "p0" else "p0"
            s1 = None if stepless else rng.randint(0, horizon)
            s2 = None if stepless else rng.randint(0, horizon)
            if p1 == p2 and s1 == s2:
                continue
            l1 = _lit(p1, negated=rng.choice((False, True)), step=s1)
            l2 = _lit(p2, negated=rng.choice((False, True)), step=s2)
            clause = _imp_clause(l1, l2) if ctype == "implication" else _disj_clause(l1, l2)
        if _temporal_clause_sat(clause, horizon, planted):
            clauses.append(clause)
    return {
        "theory": "temporal_clause_logic",
        "propositions": props,
        "horizon": horizon,
        "clauses": clauses,
    }


def test_temporal_seeded_random_exact_model_count_crosscheck() -> None:
    # R4 [internal-invariants] / P6 [solver-consensus]: exact brute-force cross-check
    rng = random.Random(202632)
    sat_checked = 0
    unique_count = 0
    non_unique_count = 0

    for idx in range(160):
        horizon = rng.choice((1, 2))
        n_vars = 2 * (horizon + 1)
        n_clauses = rng.randint(1, n_vars) if idx % 2 == 0 else rng.randint(n_vars + 2, 3 * n_vars)
        spec = _sample_random_temporal_sat_spec(rng, horizon, n_clauses)
        model_count = _count_temporal_models(spec)
        assert model_count >= 1
        cert = _certify_temporal(spec, uniqueness_by="generator_admission")
        is_unique = model_count == 1
        assert temporal_verify_candidate(cert)[0] is is_unique
        assert temporal_verify(cert, require_cert=True) is is_unique
        sat_checked += 1
        if is_unique:
            unique_count += 1
        else:
            non_unique_count += 1
        if sat_checked >= 70 and unique_count >= 15 and non_unique_count >= 20:
            break

    assert sat_checked >= 50
    assert unique_count >= 10
    assert non_unique_count >= 15
