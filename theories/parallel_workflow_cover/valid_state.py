"""
Valid-state stub for parallel_workflow_cover (T2.2b).

T2.2b has no start/goal states. This function exists only to satisfy the
abstract TheoryBase interface; it always returns True.
"""


def valid_state(spec: dict, state: dict) -> bool:
    return True
