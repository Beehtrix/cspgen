from theories.step_precedence.solver import StepPrecedenceTheory

_THEORY = StepPrecedenceTheory()

_BASE_SPEC = {
    "entities": ["step_1", "step_2", "step_3"],
    "dependencies": [["step_1", "step_2"], ["step_2", "step_3"]],
}


def test_boundary_conditions_noop():
    _THEORY.validate_boundary_conditions(_BASE_SPEC)
