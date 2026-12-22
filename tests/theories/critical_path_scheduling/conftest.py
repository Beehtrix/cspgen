"""
Shared pytest fixtures for critical_path_scheduling theory tests.

Provides the regression pin spec (linear chain A->B->C, deadline=9) as a fixture
available to all tests in this package.
"""

import json
import os

import pytest


@pytest.fixture
def regression_spec():
    path = os.path.join(
        os.path.dirname(__file__),
        "..", "..", "..", "specs", "critical_path_scheduling", "linear_chain_3_d9.json",
    )
    with open(os.path.normpath(path)) as f:
        return json.load(f)
