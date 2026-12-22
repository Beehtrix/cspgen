"""
P7 [cert-coercion] - Certificate String Enum Coercion.

sat_certificate values must be validated against {"SAT", "UNSAT"} before any
boolean equivalence is computed. Unrecognized strings must raise ValueError at
the spec boundary - not silently coerce to False via == "SAT".

Integration section confirms that certificate mutations propagate to the verify()
return value - a corrupted cert must make verify() return False, not just make an
internal function return (False, reason) in isolation.

See docs/guides/code_audit_criteria.md P7 [cert-coercion].
"""

import pytest

from theories.step_precedence.verifier import verify as step_precedence_verify

# ---------------------------------------------------------------------------
# Inline spec fixtures
# ---------------------------------------------------------------------------

# step_precedence: valid DAG - linear chain A->B->C
_STEP_PRECEDENCE_LINEAR = {
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"]],
}

# step_precedence: cyclic graph - A->B->C->A is not a DAG
_STEP_PRECEDENCE_CYCLIC = {
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"], ["C", "A"]],
}


# ===========================================================================
# P7 [cert-coercion] - Certificate string enum validated before boolean coercion
# ===========================================================================

def test_step_precedence_sat_certificate_unrecognized_value_raises():
    bad = {**_STEP_PRECEDENCE_LINEAR, "sat_certificate": "UNKNOWN"}
    with pytest.raises(ValueError, match="invalid sat_certificate"):
        step_precedence_verify(bad)


def test_step_precedence_sat_certificate_lowercase_typo_raises():
    bad = {**_STEP_PRECEDENCE_LINEAR, "sat_certificate": "sat"}
    with pytest.raises(ValueError, match="invalid sat_certificate"):
        step_precedence_verify(bad)


def test_step_precedence_sat_certificate_contradicts_solver_outcome():
    # Spec is a valid DAG (SAT), but sat_certificate claims UNSAT - stored disagrees
    spec = {**_STEP_PRECEDENCE_LINEAR, "sat_certificate": "UNSAT"}
    result = step_precedence_verify(spec)
    assert result is False


# ===========================================================================
# Integration: cert mutations propagate to verify() return value
# ===========================================================================

def test_step_precedence_pipeline_rejects_cycle_cert_broken_continuity():
    # A->B is valid; then C->A is valid; but B != C so the walk breaks mid-step
    spec = {
        **_STEP_PRECEDENCE_CYCLIC,
        "unsat_certificate": {"cycle": [["A", "B"], ["C", "A"]]},
    }
    assert step_precedence_verify(spec) is False


def test_step_precedence_pipeline_rejects_cycle_cert_phantom_edge():
    # A->C is not in deps [A->B, B->C, C->A]; must fail at edge membership
    spec = {
        **_STEP_PRECEDENCE_CYCLIC,
        "unsat_certificate": {"cycle": [["A", "C"], ["C", "A"], ["A", "B"], ["B", "A"]]},
    }
    assert step_precedence_verify(spec) is False


def test_step_precedence_pipeline_rejects_ordering_cert_precedence_swap():
    # B before A violates the A->B edge
    spec = {**_STEP_PRECEDENCE_LINEAR, "Order": ["B", "A", "C"]}
    assert step_precedence_verify(spec) is False


def test_step_precedence_pipeline_accepts_valid_ordering_cert():
    spec = {**_STEP_PRECEDENCE_LINEAR, "Order": ["A", "B", "C"]}
    assert step_precedence_verify(spec) is True
