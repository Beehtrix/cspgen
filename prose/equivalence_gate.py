"""
verify that an extracted spec encodes the same puzzle as the original.

The gate delegates to theory.equivalence_check() for the correctness test,
and theory.diagnose() for the specific error code used as a correction hint.

Theory-specific logic (graph isomorphism for pair_exclusion; entity-set + edge-set
equality for step_precedence) lives in each theory's solver.py, not here.
"""

from theories.base import TheoryBase


def check(theory: TheoryBase, spec_orig: dict, spec_extr: dict) -> tuple[bool, str | None]:
    """
    Return (True, None) if spec_extr encodes the same puzzle as spec_orig.
    Return (False, error_reason) otherwise, where error_reason is a theory-specific
    string suitable as a correction hint for the next wrap attempt.
    """
    if not theory.required_fields().issubset(spec_extr.keys()):
        return False, "missing_fields"

    passed = theory.equivalence_check(spec_orig, spec_extr)
    if passed is True:
        return True, None
    if passed is None:
        return False, "equivalence_undecidable"

    # equivalence_check returned False but didn't explain why.
    # Delegate to theory.diagnose() for a specific correction hint.
    return False, theory.diagnose(spec_orig, spec_extr)
