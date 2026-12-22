"""
Tests for the theories.dimensions module (Dimension enum, DimensionMismatchError).
"""
from theories.dimensions import DimensionMismatchError


def test_dimension_mismatch_error_is_value_error():
    assert issubclass(DimensionMismatchError, ValueError)
