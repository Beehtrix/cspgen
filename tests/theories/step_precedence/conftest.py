"""
Shared pytest fixtures for step_precedence theory tests.

Provides the regression pin spec (linear chain of 3 steps) as a fixture
available to all tests in this package.
"""

import json
import os

import pytest


@pytest.fixture
def regression_spec():
    path = os.path.join(
        os.path.dirname(__file__),
        "..", "..", "..", "specs", "step_precedence", "linear_chain_3.json",
    )
    with open(os.path.normpath(path)) as f:
        return json.load(f)
