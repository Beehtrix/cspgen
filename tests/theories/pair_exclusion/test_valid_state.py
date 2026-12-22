"""
Unit tests for theories/pair_exclusion/valid_state.py.

Goal: verify that valid_state() correctly identifies safe and unsafe states
for a pair_exclusion puzzle. A state is unsafe when a predated pair is left
on the unattended bank (escort absent). Pure Python, no solver dependency.
"""

import pytest

from theories.pair_exclusion.valid_state import valid_state

_SPEC = {
    "escort": "F",
    "predation": [["W", "G"], ["G", "C"]],
}


@pytest.mark.parametrize("state, expected", [
    ({"F": "L", "W": "L", "G": "L", "C": "L"}, True),   # all on same bank
    ({"F": "R", "W": "L", "G": "R", "C": "L"}, True),   # escort on R, predators separated
    ({"F": "R", "W": "L", "G": "L", "C": "R"}, False),  # W and G both unattended
    ({"F": "L", "W": "L", "G": "R", "C": "R"}, False),  # G and C both unattended
    ({"F": "R", "W": "R", "G": "R", "C": "R"}, True),   # all on goal bank
])
def test_valid_state(state, expected):
    assert valid_state(_SPEC, state) == expected


def test_valid_state_missing_escort_raises_value_error():
    with pytest.raises(ValueError, match="escort"):
        valid_state(_SPEC, {"W": "L", "G": "L", "C": "L"})


def test_valid_state_missing_spec_key_raises_key_error():
    with pytest.raises(KeyError, match="escort"):
        valid_state({"predation": []}, {"F": "L"})


def test_valid_state_unhashable_endpoint_raises_value_error():
    with pytest.raises(ValueError, match="hashable"):
        valid_state({"escort": "F", "predation": [[{}, "G"]]}, {"F": "L", "G": "L"})
