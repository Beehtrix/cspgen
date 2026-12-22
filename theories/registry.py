"""
Theory registry: maps theory name -> verify callable.
Each registered verifier implements: (spec: dict, name: str = "spec") -> bool.

This repository employs three verification patterns, each addressing a distinct
failure mode at a different lifecycle stage and serving a different audience:

  Pattern 1: Multi-Solver Consensus  [Auditor / CI - offline]
    Audience: Catalog auditor running batch verification.
    Failure mode: False-UNSAT, solver timeouts, or optimization metric drift
    (e.g., off-by-one in L_min / N_paths).
    How: Solves from scratch using 2-3 independent engines and cross-checks verdicts.
    Note: Crucial for theories lacking compact structural UNSAT proofs (e.g.,
    pair_exclusion). For theories with local certificates (e.g., step_precedence
    cycle certificates), consensus serves as additional cross-validation.
    - pair_exclusion/verifier.py (Z3+BFS, NetworkX, Clingo/ASP)  -> Registered below
    - step_precedence/verifier.py (NetworkX, graphlib)            -> Registered below
    - critical_path_scheduling/verifier.py (NetworkX DP, Z3, BF-DFS) -> Registered below

  Pattern 2: Linear Certifying Verification  [Consumer / Grader - fast]
    Audience: Downstream grader / evaluation harness.
    Failure mode: Evaluation latency and solver dependencies in test environments.
    How: O(|V|+|E|) certificate check using pure arithmetic - zero search, no heavy solvers.
    - critical_path_scheduling/certifying_verifier.py
      (Standalone utility: verifies (schedule, spec) or (path, spec). Not
       registered below because it evaluates candidate certificates, not bare specs.)
    Architectural note: In Level 1 DAG theories (step_precedence), Pattern 2 collapses
    into Pattern 3 by design - the topological order is both solver model and witness,
    so replay_validator.py already fulfills this role without an extra file.
    critical_path_scheduling requires Pattern 2 separately: Pattern 3 validates raw
    solver variable assignments; Pattern 2 verifies an externally-submitted schedule dict.

  Pattern 3: Solver Replay Validation  [Producer / Generator - online]
    Audience: Candidate generator pipeline.
    Failure mode: Solver encoding bugs (false-SAT). The engine satisfies the logical
    AST/encoding it was handed, but violates an implicit domain rule or frame axiom.
    How: Step-by-step state simulation against first-principle domain rules.
    - theories/*/replay_validator.py
      (Internal only; invoked via theory.validate_witness() in verifiers/gates.py.
       NOT reachable from tools/verify_puzzle.py.)

CLI Tooling (tools/verify_puzzle.py):
  Reads spec JSONs and dispatches registered Pattern 1 verifiers via THEORY_REGISTRY.
"""

from functools import partial

from theories.binary_clause_logic.verifier import (
    verify as _binary_clause_logic_verify,
)
from theories.bipartite_vertex_cover.verifier import (
    verify as _bipartite_vertex_cover_verify,
)
from theories.critical_path_scheduling.verifier import (
    verify as _critical_path_scheduling_verify,
)
from theories.pair_exclusion.verifier import verify as _pair_exclusion_verify
from theories.parallel_workflow_cover.verifier import (
    verify as _parallel_workflow_cover_verify,
)
from theories.step_precedence.verifier import verify as _step_precedence_verify
from theories.temporal_clause_logic.verifier import (
    verify as _temporal_clause_logic_verify,
)
from theories.weighted_exclusion.verifier import verify as _weighted_exclusion_verify

THEORY_REGISTRY = {
    "pair_exclusion": _pair_exclusion_verify,
    "step_precedence": partial(_step_precedence_verify, require_cert=True),
    "critical_path_scheduling": partial(_critical_path_scheduling_verify, require_cert=True),
    "parallel_workflow_cover": partial(_parallel_workflow_cover_verify, require_cert=True),
    "binary_clause_logic": partial(_binary_clause_logic_verify, require_cert=True),
    "bipartite_vertex_cover": partial(_bipartite_vertex_cover_verify, require_cert=True),
    "weighted_exclusion": partial(_weighted_exclusion_verify, require_cert=True),
    "temporal_clause_logic": partial(_temporal_clause_logic_verify, require_cert=True),
}
