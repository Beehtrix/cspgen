"""
Gate chain integration tests for step_precedence theory.

Exercises run_gates() against step_precedence SAT/UNSAT twin pairs.
T2.1 has has_scalar_bound()=False, so Gates 3 and 4 are skipped: run_gates
returns GateResult(passed=True) after replay validation without calling
make_unconstrained or the scalar cliff methods.
"""


from theories.step_precedence.solver import StepPrecedenceTheory
from verifiers.gates import run_gates

_THEORY = StepPrecedenceTheory()


# --- full chain regression pin -----------------------------------------------

def test_regression_pin_full_gate_chain(regression_spec):
    result_sat = _THEORY.solve(regression_spec)
    result_unsat = _THEORY.solve(_THEORY.make_twin(regression_spec))

    assert result_sat.sat
    assert result_sat.formal_record["N_ord"] == 1
    assert result_sat.formal_record["longest_path_hops"] == 2
    assert not result_unsat.sat
    assert run_gates(regression_spec, result_sat, result_unsat).passed


def test_diamond_full_gate_chain():
    spec = {
        "theory": "step_precedence",
        "entities": ["A", "B", "C", "D"],
        "dependencies": [["A", "B"], ["A", "C"], ["B", "D"], ["C", "D"]],
    }
    result_sat = _THEORY.solve(spec)
    result_unsat = _THEORY.solve(_THEORY.make_twin(spec))

    assert result_sat.sat
    assert result_sat.formal_record["N_ord"] == 2
    assert not result_unsat.sat
    assert run_gates(spec, result_sat, result_unsat).passed


# --- gate failure paths -------------------------------------------------------

def test_gate1_sat_twin_is_unsat(regression_spec):
    # Swap: pass the UNSAT result as result_sat - Gate 1 must reject
    result_unsat = _THEORY.solve(_THEORY.make_twin(regression_spec))
    gate_result = run_gates(regression_spec, result_unsat, result_unsat)
    assert not gate_result.passed
    assert gate_result.gate == 1


def test_gate2_unsat_twin_is_sat(regression_spec):
    # Swap: pass the SAT result as result_unsat - Gate 2 must reject
    result_sat = _THEORY.solve(regression_spec)
    gate_result = run_gates(regression_spec, result_sat, result_sat)
    assert not gate_result.passed
    assert gate_result.gate == 2
