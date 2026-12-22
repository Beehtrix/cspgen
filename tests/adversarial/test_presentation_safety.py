"""
R6 [error-handling] - Presentation Crash Immunity.

_print_report and _validate_spec must not crash when entity IDs are integers
or when the missing-entity set contains mixed types (int + str). The guards
that protect against these crashes:

  - _print_report: no entity-value formatting that calls sorted() without key=str
  - _validate_spec: sorted(missing, key=str) prevents TypeError when missing
    contains values of mixed types that Python cannot compare natively.

See docs/guides/code_audit_criteria.md R6 [error-handling].
"""

import pytest

from theories.critical_path_scheduling.verifier import (
    _validate_spec as critical_path_scheduling_validate_spec,
)
from theories.critical_path_scheduling.verifier import (
    verify,
)
from theories.pair_exclusion.verifier import (
    _validate_spec as pair_exclusion_validate_spec,
)
from theories.step_precedence.verifier import verify as step_precedence_verify
from theories.weighted_exclusion.verifier import (
    _validate_spec as weighted_exclusion_validate_spec,
)
from theories.weighted_exclusion.verifier import (
    verify as weighted_exclusion_verify,
)

# ===========================================================================
# Integer entity IDs in the full verification pipeline
# ===========================================================================

def test_print_report_supports_integer_entities(capsys):
    spec = {
        "entities": [0, 1, 2],
        "dependencies": [[0, 1], [1, 2]],
        "durations": {0: 3, 1: 4, 2: 2},
        "deadline": 10,  # SAT: CP = 9 <= 10
    }
    result = verify(spec, name="int-entity-spec")
    assert result is True
    out = capsys.readouterr().out
    assert "PASS" in out


# ===========================================================================
# Mixed-type missing-entity set in error path
# ===========================================================================

def test_spec_diff_formatting_with_mixed_entity_types():
    # entities = ["A", 1, "B"]; durations only covers "A"
    # missing = {1, "B"} - mixed str/int
    # Without key=str: sorted({1, "B"}) raises TypeError in Python 3
    with pytest.raises(ValueError, match="missing entities"):
        critical_path_scheduling_validate_spec({
            "entities": ["A", 1, "B"],
            "durations": {"A": 3},
            "deadline": 5,
        })


# ===========================================================================
# pair_exclusion: mixed-type object set in error path (R6 [error-handling])
# ===========================================================================

def test_pair_exclusion_diff_formatting_does_not_crash_on_mixed_type_objects():
    # objects = ["A", 1, "B"]; start only covers "A"
    # missing = {1, "B"} - mixed str/int
    # Without key=str in sorted(): raises TypeError before ValueError
    with pytest.raises(ValueError, match="missing objects"):
        pair_exclusion_validate_spec({
            "objects": ["A", 1, "B"],
            "escort": "A",
            "capacity": 1,
            "start": {"A": "L"},       # missing 1 and "B"
            "goal": {"A": "R", 1: "R", "B": "R"},
            "predation": [],
        })


# ===========================================================================
# step_precedence: integer entity IDs in the full verification pipeline
# ===========================================================================

def test_step_precedence_print_report_supports_integer_entities(capsys):
    spec = {
        "entities": [0, 1, 2],
        "dependencies": [[0, 1], [1, 2]],
    }
    result = step_precedence_verify(spec, name="int-entity-sp-spec")
    assert result is True
    out = capsys.readouterr().out
    assert "PASS" in out


# ===========================================================================
# weighted_exclusion: integer entity IDs and mixed-type entity sets (R6 [error-handling])
# ===========================================================================


def test_weighted_exclusion_print_report_supports_integer_entities(capsys):
    spec = {
        "entities": [0, 1, 2],
        "conflicts": [[0, 1], [1, 2]],
        "weights": {0: 1.0, 1: 1.0, 2: 1.0},
        "budget": 1.0,
    }
    result = weighted_exclusion_verify(spec, name="int-entity-we-spec")
    assert result is True
    out = capsys.readouterr().out
    assert "PASS" in out


def test_weighted_exclusion_diff_formatting_with_mixed_entity_types():
    with pytest.raises(ValueError, match="missing from 'weights'"):
        weighted_exclusion_validate_spec({
            "entities": ["A", 1, "B"],
            "conflicts": [],
            "weights": {"A": 1.0},
            "budget": 1.0,
        })

    with pytest.raises(ValueError, match="keys not in entities"):
        weighted_exclusion_validate_spec({
            "entities": ["A", 1, "B"],
            "conflicts": [],
            "weights": {"A": 1.0, 1: 1.0, "B": 1.0, "Z": 1.0, 2: 1.0},
            "budget": 1.0,
        })
