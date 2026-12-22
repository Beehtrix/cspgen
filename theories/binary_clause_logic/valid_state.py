"""
Structural state validity check for binary_clause_logic.

binary_clause_logic has no positional state (no start/goal assignment).
A spec encodes a 2-SAT formula; there is no runtime state to validate.
This function exists to satisfy the TheoryBase interface and always returns True.
"""


def valid_state(spec: dict, state: dict) -> bool:
    return True
