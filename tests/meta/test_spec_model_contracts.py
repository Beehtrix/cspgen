"""
Cross-theory regression guard: every model_validator must end with `return self`.

In Pydantic v2, a @model_validator(mode="after") that does not return self causes
model_validate() to return None silently.  This parametrized test catches that
regression across all registered model classes.
"""
import pytest

from theories.binary_clause_logic.spec_models import (
    BinaryClauseLogicSpec,
    BinaryClauseLogicUnitResult,
    CertifiedBinaryClauseLogicSpec,
)
from theories.bipartite_vertex_cover.spec_models import (
    BipartiteVertexCoverSpec,
    BipartiteVertexCoverUnitResult,
    CertifiedBipartiteVertexCoverSpec,
    MatchingUnsatCertificate,
    VertexCoverSatCertificate,
)
from theories.critical_path_scheduling.spec_models import (
    CertifiedCriticalPathSchedulingSpec,
    CriticalPathSchedulingSemantics,
    CriticalPathSchedulingSpec,
    UnsatTwinSpec,
)
from theories.macro_dag_certified import CertifiedMacroDAGSpec, MacroDAGEdge
from theories.pair_exclusion.spec_models import (
    BFSFrontierOptimalityCertificate,
    CertifiedPuzzleSpec,
    ComputationalOptimalityCertificate,
    PairExclusionSemantics,
    PairExclusionSpec,
    PairExclusionUnitResult,
    PuzzleGrade,
    StructuralOptimalityCertificate,
    WitnessStep,
)
from theories.pair_exclusion.spec_models import (
    UnsatCertificate as PairExclusionUnsatCertificate,
)
from theories.parallel_workflow_cover.spec_models import (
    CertifiedParallelWorkflowCoverSpec,
    ParallelWorkflowCoverSpec,
    ParallelWorkflowCoverUnitResult,
    UnsatAntichainCertificate,
    UnsatCycleCertificate,
)
from theories.parallel_workflow_cover.spec_models import (
    SatCertificate as ParallelWorkflowCoverSatCertificate,
)
from theories.step_precedence.spec_models import (
    CertifiedStepPrecedenceSpec,
    StepPrecedenceSemantics,
    StepPrecedenceSpec,
    StepPrecedenceUnitResult,
)
from theories.step_precedence.spec_models import (
    UnsatCertificate as StepPrecedenceUnsatCertificate,
)
from theories.temporal_clause_logic.spec_models import (
    CertifiedTemporalClauseLogicSpec,
    ClauseLiteral,
    DisjunctionClause,
    ImplicationClause,
    TemporalClauseLogicSatCertificate,
    TemporalClauseLogicSemantics,
    TemporalClauseLogicSpec,
    TemporalClauseLogicUnitResult,
    TemporalClauseLogicUnsatCertificate,
)
from theories.weighted_exclusion.spec_models import (
    CertifiedWeightedExclusionSpec,
    MinCutUnsatCertificate,
    WeightedExclusionSatCertificate,
    WeightedExclusionSemantics,
    WeightedExclusionSpec,
    WeightedExclusionUnitResult,
)

# ---------------------------------------------------------------------------
# Inline minimal valid fixtures (one per model class)
# ---------------------------------------------------------------------------

_PAIR_EXCLUSION_AUTHORING = {
    "theory": "pair_exclusion",
    "objects": ["Farmer", "Wolf", "Goat", "Cabbage"],
    "escort": "Farmer",
    "start": {"Farmer": "L", "Wolf": "L", "Goat": "L", "Cabbage": "L"},
    "goal":  {"Farmer": "R", "Wolf": "R", "Goat": "R", "Cabbage": "R"},
    "predation": [["Wolf", "Goat"], ["Goat", "Cabbage"]],
    "capacity": 1,
}

# Minimal 3-object certified pair_exclusion spec: E (escort), A, B.
# capacity=1, tau=1, L_min=3, N_paths=2, solvable_at_tau=True.
_PAIR_EXCLUSION_CERTIFIED = {
    "theory": "pair_exclusion",
    "objects": ["E", "A", "B"],
    "escort": "E",
    "start": {"E": "L", "A": "L", "B": "L"},
    "goal":  {"E": "R", "A": "R", "B": "R"},
    "predation": [["A", "B"]],
    "capacity": 1,
    "tau": 1,
    "L_min": 3,
    "N_paths": 2,
    "sat_certificate": "SAT",
    "witness": [
        {"step": 1, "cargo": ["A"], "dir": "L->R"},
        {"step": 2, "cargo": [],    "dir": "R->L"},
        {"step": 3, "cargo": ["B"], "dir": "L->R"},
    ],
    "puzzle_grade": {
        "tier": "A", "score": 50, "n_backtracking_steps": 0,
        "unique_solution": False, "rejection_reasons": [],
    },
    "optimality_certificate": {
        "type": "computational", "solver": "Z3_BMC",
        "depth_checked": 2, "proven_lower_bound": 3, "claim": "depth 2 exhausted",
    },
    "solvable_at_tau": True,
    "sat": True,
    "unsat_certificate": {
        "type": "structural", "theorem": "Koenig",
        "capacity": 0, "tau": 1, "matching": [["A", "B"]],
        "proof": "Maximum matching {A,B} has size 1; tau=1; capacity 0 < tau = unsolvable.",
        "argument": "3-object ferry with one predation pair is structurally UNSAT at capacity 0.",
    },
}

_PAIR_EXCLUSION_SEMANTICS = {
    "capacity_excludes_escort": True,
    "escort_suppresses_predation_on_bank_and_boat": True,
    "predation_undirected": True,
}

_PAIR_EXCLUSION_WITNESS_STEP = {
    "step": 1,
    "cargo": ["A"],
    "dir": "L->R",
}

_PAIR_EXCLUSION_PUZZLE_GRADE = {
    "tier": "A",
    "score": 50,
    "n_backtracking_steps": 0,
    "unique_solution": False,
    "rejection_reasons": [],
}

_PAIR_EXCLUSION_UNSAT_CERT = {
    "type": "structural",
    "theorem": "Koenig",
    "capacity": 0,
    "tau": 1,
    "matching": [["A", "B"]],
    "proof": "Maximum matching {A,B} has size 1; tau=1; capacity 0 < tau = unsolvable.",
    "argument": "3-object ferry with one predation pair is structurally UNSAT at capacity 0.",
}

_PAIR_EXCLUSION_STRUCTURAL_OPT_CERT = {
    "type": "structural",
    "theorem": "Q7",
    "proven_lower_bound": 3,
    "witness_length": 3,
    "parity": "odd",
    "claim": "Empty-predation shuttle lower bound is 3 crossings.",
}

_PAIR_EXCLUSION_COMPUTATIONAL_OPT_CERT = {
    "type": "computational",
    "solver": "Z3_BMC",
    "depth_checked": 2,
    "proven_lower_bound": 3,
    "claim": "depth 2 exhausted",
}

_PAIR_EXCLUSION_BFS_FRONTIER_OPT_CERT = {
    "type": "bfs_frontier",
    "proven_lower_bound": 3,
    "witness_length": 3,
    "frontier_sizes": [1, 2, 1],
    "frontier_store": None,
    "parity": "odd",
}

_PAIR_EXCLUSION_UNIT_RESULT_SAT = {
    "tau": 1,
    "L_min": 3,
    "N_paths": 2,
    "sat_certificate": "SAT",
    "unsat_certificate": None,
}

_PAIR_EXCLUSION_UNIT_RESULT_UNSAT = {
    "tau": 1,
    "L_min": None,
    "N_paths": 0,
    "sat_certificate": None,
    "unsat_certificate": "UNSAT",
}

_STEP_PRECEDENCE_SEMANTICS = {
    "dependency_direction": "prerequisite_before_dependent",
    "strict_total_order": True,
}

_STEP_PRECEDENCE_UNSAT_CERT = {
    "type": "cycle",
    "cycle": [["A", "B"], ["B", "A"]],
    "proof": "Cycle A -> B -> A prevents any topological ordering.",
}

_STEP_PRECEDENCE_UNIT_RESULT_SAT = {
    "is_dag": True,
    "N_ord": 1,
    "Order": ["A", "B", "C"],
    "longest_path_hops": 2,
    "sat_certificate": "SAT",
    "unsat_certificate": None,
}

_STEP_PRECEDENCE_UNIT_RESULT_UNSAT = {
    "is_dag": False,
    "N_ord": None,
    "Order": None,
    "longest_path_hops": None,
    "sat_certificate": None,
    "unsat_certificate": _STEP_PRECEDENCE_UNSAT_CERT,
}

_STEP_PRECEDENCE_AUTHORING = {
    "theory": "step_precedence",
    "entities": ["A", "B"],
    "dependencies": [["A", "B"]],
}

# Minimal chain-3 certified step_precedence spec.
# ordering A->B->C respects all deps; cycle cert adds back-edge C->A.
_STEP_PRECEDENCE_CERTIFIED = {
    "theory": "step_precedence",
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"]],
    "Order": ["A", "B", "C"],
    "N_ord": 1,
    "longest_path_hops": 2,
    "sat_certificate": "SAT",
    "unsat_certificate": None,
    "sat": True,
    "twin_path": None,
}

_CRITICAL_PATH_SCHEDULING_AUTHORING = {
    "theory": "critical_path_scheduling",
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"]],
    "durations": {"A": 3, "B": 4, "C": 2},
    "deadline": 9,
}

# chain-3 critical_path_scheduling SAT single-trace; CP=9, deadline=9.
_CRITICAL_PATH_SCHEDULING_CERTIFIED = {
    "theory": "critical_path_scheduling",
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"]],
    "durations": {"A": 3, "B": 4, "C": 2},
    "deadline": 9,
    "critical_path_length": 9,
    "critical_path": ["A", "B", "C"],
    "Order": ["A", "B", "C"],
    "sat_certificate": {
        "type": "schedule",
        "schedule": {"A": 0, "B": 3, "C": 7},
        "makespan": 9,
    },
    "unsat_certificate": None,
    "sat": True,
    "twin_path": None,
}

_CRITICAL_PATH_SCHEDULING_SEMANTICS = {
    "dependency_direction": "finish_to_start",
    "deadline_inclusive": True,
    "unlimited_parallelism": True,
}

_CRITICAL_PATH_SCHEDULING_UNSAT_TWIN = {
    "theory": "critical_path_scheduling",
    "entities": ["A", "B", "C"],
    "dependencies": [["A", "B"], ["B", "C"]],
    "durations": {"A": 3, "B": 4, "C": 2},
    "deadline": 0,
}

_WEIGHTED_EXCLUSION_SEMANTICS = {
    "budget_inclusive": True,
    "conflicts_undirected": True,
    "cover_requirement": "at_least_one_endpoint_per_conflict",
}

_WEIGHTED_EXCLUSION_AUTHORING = {
    "theory": "weighted_exclusion",
    "entities": ["A", "B"],
    "conflicts": [["A", "B"]],
    "weights": {"A": 2.0, "B": 3.0},
    "budget": 2.0,
}

_WEIGHTED_EXCLUSION_CERTIFIED_SAT = {
    "theory": "weighted_exclusion",
    "entities": ["A", "B"],
    "conflicts": [["A", "B"]],
    "weights": {"A": 2.0, "B": 3.0},
    "budget": 2.0,
    "cut_weight": 2.0,
    "sat": True,
    "twin_path": None,
    "cover": ["A"],
    "bipartition": [["A"], ["B"]],
    "cut_partition": None,
    "flow_dict": {"A": {"B": 2.0}, "B": {}},
    "sat_certificate": {
        "type": "min_cover",
        "cover": ["A"],
        "cover_weight": 2.0,
        "proof": "Cover ['A'] has weight 2.0 <= budget 2.0.",
    },
    "unsat_certificate": None,
    "n": 2,
    "solver_agreement": "NetworkX",
}

_WEIGHTED_EXCLUSION_CERTIFIED_UNSAT = {
    "theory": "weighted_exclusion",
    "entities": ["A", "B"],
    "conflicts": [["A", "B"]],
    "weights": {"A": 2.0, "B": 3.0},
    "budget": 1.0,
    "cut_weight": 2.0,
    "sat": False,
    "twin_path": None,
    "cover": None,
    "bipartition": [["A"], ["B"]],
    "cut_partition": [[], ["A", "B"]],
    "flow_dict": {"A": {"B": 2.0}, "B": {}},
    "sat_certificate": None,
    "unsat_certificate": {
        "type": "min_cut",
        "cut_weight": 2.0,
        "bipartition": [["A"], ["B"]],
        "cut_partition": [[], ["A", "B"]],
        "flow_dict": {"A": {"B": 2.0}, "B": {}},
        "proof": "Max-Flow Min-Cut: tau_w(G) = 2.0 > budget = 1.0",
        "argument": "Minimum weighted cover has weight 2.0 > 1.0.",
    },
    "n": 2,
    "solver_agreement": "NetworkX",
}

_WEIGHTED_EXCLUSION_SAT_CERT = {
    "type": "min_cover",
    "cover": ["A"],
    "cover_weight": 2.0,
    "proof": "Cover ['A'] has weight 2.0 <= budget 2.0.",
}

_WEIGHTED_EXCLUSION_UNSAT_CERT = {
    "type": "min_cut",
    "cut_weight": 2.0,
    "bipartition": [["A"], ["B"]],
    "cut_partition": [[], ["A", "B"]],
    "flow_dict": {"A": {"B": 2.0}, "B": {}},
    "proof": "Max-Flow Min-Cut: tau_w(G) = 2.0 > budget = 1.0",
    "argument": "Minimum weighted cover has weight 2.0 > 1.0.",
}

_WEIGHTED_EXCLUSION_UNIT_RESULT = {
    "cut_weight": 2.0,
    "Cut_weight": 2.0,
    "cover": ["A"],
    "bipartition": [["A"], ["B"]],
    "flow_dict": {"A": {"B": 2.0}, "B": {}},
    "sat_certificate": "SAT",
    "unsat_certificate": None,
}

_WEIGHTED_EXCLUSION_UNIT_RESULT_UNSAT = {
    "cut_weight": 2.0,
    "Cut_weight": None,
    "cover": None,
    "bipartition": [["A"], ["B"]],
    "flow_dict": {"A": {"B": 2.0}, "B": {}},
    "sat_certificate": None,
    "unsat_certificate": _WEIGHTED_EXCLUSION_UNSAT_CERT,
}

_TEMPORAL_CLAUSE_LOGIC_IMPLICATION = {
    "type": "implication",
    "ante": {"var": "a", "negated": False, "step": 0},
    "cons": {"var": "b", "negated": True, "step": 0},
}

_TEMPORAL_CLAUSE_LOGIC_DISJUNCTION = {
    "type": "disjunction",
    "literals": [
        {"var": "b", "negated": False, "step": 0},
        {"var": "a", "negated": True, "step": 1},
    ],
}

_TEMPORAL_CLAUSE_LOGIC_CLAUSES = [
    {"type": "assertion", "lit": {"var": "a", "negated": False, "step": 0}},
    _TEMPORAL_CLAUSE_LOGIC_IMPLICATION,
    _TEMPORAL_CLAUSE_LOGIC_DISJUNCTION,
    {
        "type": "implication",
        "ante": {"var": "a", "negated": True, "step": 1},
        "cons": {"var": "b", "negated": False, "step": 1},
    },
]

_TEMPORAL_CLAUSE_LOGIC_AUTHORING = {
    "theory": "temporal_clause_logic",
    "propositions": ["a", "b"],
    "horizon": 1,
    "clauses": _TEMPORAL_CLAUSE_LOGIC_CLAUSES,
}

_TEMPORAL_CLAUSE_LOGIC_SAT_CERT = {
    "type": "truth_assignment",
    "assignment": {"a": [True, False], "b": [False, True]},
}

_TEMPORAL_CLAUSE_LOGIC_SCC = [
    {"var": "a", "step": 0, "negated": False},
    {"var": "a", "step": 0, "negated": True},
    {"var": "a", "step": 1, "negated": False},
    {"var": "a", "step": 1, "negated": True},
    {"var": "b", "step": 0, "negated": False},
    {"var": "b", "step": 0, "negated": True},
    {"var": "b", "step": 1, "negated": False},
    {"var": "b", "step": 1, "negated": True},
]

_TEMPORAL_CLAUSE_LOGIC_UNSAT_CERT = {
    "type": "contradiction",
    "var": "a",
    "step": 0,
    "scc": _TEMPORAL_CLAUSE_LOGIC_SCC,
    "proof": "variable 'a' at step 0 and its negation are in the same SCC",
}

_TEMPORAL_CLAUSE_LOGIC_CERTIFIED_SAT = {
    **_TEMPORAL_CLAUSE_LOGIC_AUTHORING,
    "Model": {"a": [True, False], "b": [False, True]},
    "true_count": 2,
    "sat": True,
    "name": None,
    "twin_path": None,
    "uniqueness_by": "generator_admission",
    "contradiction_var": None,
    "contradiction_step": None,
    "contradiction_scc": None,
    "unsat_reason": None,
    "sat_certificate": _TEMPORAL_CLAUSE_LOGIC_SAT_CERT,
    "unsat_certificate": None,
    "n": 2,
    "solver_agreement": "NetworkX+BF",
}

_TEMPORAL_CLAUSE_LOGIC_CERTIFIED_UNSAT = {
    "theory": "temporal_clause_logic",
    "propositions": ["a", "b"],
    "horizon": 1,
    "clauses": [
        *_TEMPORAL_CLAUSE_LOGIC_CLAUSES,
        {"type": "assertion", "lit": {"var": "b", "negated": True, "step": 1}},
    ],
    "Model": None,
    "true_count": None,
    "sat": False,
    "name": None,
    "twin_path": None,
    "uniqueness_by": None,
    "contradiction_var": "a",
    "contradiction_step": 0,
    "contradiction_scc": _TEMPORAL_CLAUSE_LOGIC_SCC,
    "unsat_reason": "contradiction",
    "sat_certificate": None,
    "unsat_certificate": _TEMPORAL_CLAUSE_LOGIC_UNSAT_CERT,
    "n": 2,
    "solver_agreement": "NetworkX+BF",
}

_TEMPORAL_CLAUSE_LOGIC_UNIT_RESULT_SAT = {
    "Model": {"a": [True, False], "b": [False, True]},
    "true_count": 2,
    "uniqueness_by": "generator_admission",
    "contradiction_var": None,
    "contradiction_step": None,
    "contradiction_scc": None,
    "unsat_reason": None,
    "sat_certificate": _TEMPORAL_CLAUSE_LOGIC_SAT_CERT,
    "unsat_certificate": None,
}

_TEMPORAL_CLAUSE_LOGIC_UNIT_RESULT_UNSAT = {
    "Model": None,
    "true_count": None,
    "uniqueness_by": None,
    "contradiction_var": "a",
    "contradiction_step": 0,
    "contradiction_scc": _TEMPORAL_CLAUSE_LOGIC_SCC,
    "unsat_reason": "contradiction",
    "sat_certificate": None,
    "unsat_certificate": _TEMPORAL_CLAUSE_LOGIC_UNSAT_CERT,
}

_BIPARTITE_VERTEX_COVER_SAT_CERT = {
    "type": "vertex_cover",
    "cover": ["A"],
    "proof": "Cover ['A'] hits edge [A, B] with size 1 <= k=1.",
}

_BIPARTITE_VERTEX_COVER_UNSAT_CERT = {
    "type": "matching",
    "matching": [["A", "B"]],
    "tau": 1,
    "proof": "Matching [A, B] of size 1 > k=0.",
    "argument": "Koenig's theorem: matching size 1 proves tau >= 1 > k=0.",
}

_BIPARTITE_VERTEX_COVER_AUTHORING = {
    "theory": "bipartite_vertex_cover",
    "vertices": ["A", "B"],
    "edges": [["A", "B"]],
    "k": 1,
}

_BIPARTITE_VERTEX_COVER_CERTIFIED_SAT = {
    "theory": "bipartite_vertex_cover",
    "vertices": ["A", "B"],
    "edges": [["A", "B"]],
    "k": 1,
    "tau": 1,
    "sat": True,
    "twin_path": None,
    "Vertex_cover": ["A"],
    "Max_matching": [["A", "B"]],
    "sat_certificate": _BIPARTITE_VERTEX_COVER_SAT_CERT,
    "unsat_certificate": None,
    "n": 2,
    "solver_agreement": "NetworkX+Z3+BF",
}

_BIPARTITE_VERTEX_COVER_CERTIFIED_UNSAT = {
    "theory": "bipartite_vertex_cover",
    "vertices": ["A", "B"],
    "edges": [["A", "B"]],
    "k": 0,
    "tau": 1,
    "sat": False,
    "twin_path": None,
    "Vertex_cover": None,
    "Max_matching": [["A", "B"]],
    "sat_certificate": None,
    "unsat_certificate": _BIPARTITE_VERTEX_COVER_UNSAT_CERT,
    "n": 2,
    "solver_agreement": "NetworkX+Z3+BF",
}

_BIPARTITE_VERTEX_COVER_UNIT_RESULT_SAT = {
    "tau": 1,
    "Vertex_cover": ["A"],
    "Max_matching": [["A", "B"]],
    "sat_certificate": "SAT",
    "unsat_certificate": None,
}

_BIPARTITE_VERTEX_COVER_UNIT_RESULT_UNSAT = {
    "tau": 1,
    "Vertex_cover": None,
    "Max_matching": [["A", "B"]],
    "sat_certificate": None,
    "unsat_certificate": _BIPARTITE_VERTEX_COVER_UNSAT_CERT,
}

_PARALLEL_WORKFLOW_COVER_SAT_CERT = {
    "type": "chain_cover",
    "cover": [["A", "B"]],
}

_PARALLEL_WORKFLOW_COVER_UNSAT_ANTICHAIN_CERT = {
    "type": "antichain",
    "members": ["A", "B"],
    "proof": "Antichain ['A', 'B'] has size 2 > workers=1.",
}

_PARALLEL_WORKFLOW_COVER_UNSAT_CYCLE_CERT = {
    "type": "cycle",
    "cycle": [["A", "B"], ["B", "A"]],
    "proof": "Cycle A -> B -> A prevents any topological ordering.",
}

_PARALLEL_WORKFLOW_COVER_AUTHORING = {
    "theory": "parallel_workflow_cover",
    "entities": ["A", "B"],
    "dependencies": [["A", "B"]],
    "workers": 1,
}

_PARALLEL_WORKFLOW_COVER_CERTIFIED_SAT = {
    "theory": "parallel_workflow_cover",
    "entities": ["A", "B"],
    "dependencies": [["A", "B"]],
    "workers": 1,
    "Antichain_size": 1,
    "Antichain_members": ["A"],
    "Chain_cover": [["A", "B"]],
    "Order": ["A", "B"],
    "sat_certificate": _PARALLEL_WORKFLOW_COVER_SAT_CERT,
    "unsat_certificate": None,
    "sat": True,
    "twin_path": None,
    "name": None,
    "n": 2,
    "solver_agreement": "NetworkX",
}

_PARALLEL_WORKFLOW_COVER_CERTIFIED_UNSAT_ANTICHAIN = {
    "theory": "parallel_workflow_cover",
    "entities": ["A", "B"],
    "dependencies": [],
    "workers": 1,
    "Antichain_size": 2,
    "Antichain_members": ["A", "B"],
    "Chain_cover": None,
    "Order": None,
    "sat_certificate": None,
    "unsat_certificate": _PARALLEL_WORKFLOW_COVER_UNSAT_ANTICHAIN_CERT,
    "sat": False,
    "twin_path": None,
    "name": None,
    "n": 2,
    "solver_agreement": "NetworkX",
}

_PARALLEL_WORKFLOW_COVER_CERTIFIED_UNSAT_CYCLE = {
    "theory": "parallel_workflow_cover",
    "entities": ["A", "B"],
    "dependencies": [["A", "B"], ["B", "A"]],
    "workers": 1,
    "Antichain_size": None,
    "Antichain_members": None,
    "Chain_cover": None,
    "Order": None,
    "sat_certificate": None,
    "unsat_certificate": _PARALLEL_WORKFLOW_COVER_UNSAT_CYCLE_CERT,
    "sat": False,
    "twin_path": None,
    "name": None,
    "n": 2,
    "solver_agreement": "NetworkX",
}

_PARALLEL_WORKFLOW_COVER_UNIT_RESULT_SAT = {
    "Antichain_size": 1,
    "Antichain_members": ["A"],
    "Chain_cover": [["A", "B"]],
    "Order": ["A", "B"],
    "unsat_reason": None,
    "sat_certificate": _PARALLEL_WORKFLOW_COVER_SAT_CERT,
    "unsat_certificate": None,
}

_PARALLEL_WORKFLOW_COVER_UNIT_RESULT_UNSAT_ANTICHAIN = {
    "Antichain_size": 2,
    "Antichain_members": ["A", "B"],
    "Chain_cover": None,
    "Order": None,
    "unsat_reason": "budget_exceeded",
    "sat_certificate": None,
    "unsat_certificate": _PARALLEL_WORKFLOW_COVER_UNSAT_ANTICHAIN_CERT,
}

_PARALLEL_WORKFLOW_COVER_UNIT_RESULT_UNSAT_CYCLE = {
    "Antichain_size": None,
    "Antichain_members": None,
    "Chain_cover": None,
    "Order": None,
    "unsat_reason": "cycle",
    "sat_certificate": None,
    "unsat_certificate": _PARALLEL_WORKFLOW_COVER_UNSAT_CYCLE_CERT,
}

_BINARY_CLAUSE_LOGIC_AUTHORING = {
    "theory": "binary_clause_logic",
    "propositions": ["a", "b"],
    "clauses": [
        {"type": "assertion", "lit": {"var": "a", "negated": False}},
        {
            "type": "implication",
            "ante": {"var": "a", "negated": False},
            "cons": {"var": "b", "negated": True},
        },
        {
            "type": "disjunction",
            "literals": [
                {"var": "a", "negated": True},
                {"var": "b", "negated": True},
            ],
        },
    ],
}

_BINARY_CLAUSE_LOGIC_SAT_CERT = {
    "type": "truth_assignment",
    "assignment": {"a": True, "b": False},
}

_BINARY_CLAUSE_LOGIC_UNSAT_CERT = {
    "type": "contradiction",
    "var": "a",
    "scc": ["a", "\u00aca"],
    "proof": "variable 'a' and its negation lie in the same SCC",
}

_BINARY_CLAUSE_LOGIC_CERTIFIED_SAT = {
    **_BINARY_CLAUSE_LOGIC_AUTHORING,
    "Model": {"a": True, "b": False},
    "uniqueness_by": "unique",
    "true_count": 1,
    "contradiction_var": None,
    "contradiction_scc": None,
    "unsat_reason": None,
    "sat_certificate": _BINARY_CLAUSE_LOGIC_SAT_CERT,
    "unsat_certificate": None,
}

_BINARY_CLAUSE_LOGIC_CERTIFIED_UNSAT = {
    "theory": "binary_clause_logic",
    "propositions": ["a"],
    "clauses": [
        {"type": "assertion", "lit": {"var": "a", "negated": False}},
        {"type": "assertion", "lit": {"var": "a", "negated": True}},
    ],
    "Model": None,
    "uniqueness_by": None,
    "true_count": None,
    "contradiction_var": "a",
    "contradiction_scc": ["a", "\u00aca"],
    "unsat_reason": "contradiction",
    "sat_certificate": None,
    "unsat_certificate": _BINARY_CLAUSE_LOGIC_UNSAT_CERT,
}

_BINARY_CLAUSE_LOGIC_UNIT_RESULT_SAT = {
    "Model": {"a": True, "b": False},
    "true_count": 1,
    "uniqueness_by": "unique",
    "contradiction_var": None,
    "contradiction_scc": None,
    "unsat_reason": None,
    "sat_certificate": _BINARY_CLAUSE_LOGIC_SAT_CERT,
    "unsat_certificate": None,
}

_BINARY_CLAUSE_LOGIC_UNIT_RESULT_UNSAT = {
    "Model": None,
    "true_count": None,
    "uniqueness_by": None,
    "contradiction_var": "a",
    "contradiction_scc": ["a", "\u00aca"],
    "unsat_reason": "contradiction",
    "sat_certificate": None,
    "unsat_certificate": _BINARY_CLAUSE_LOGIC_UNSAT_CERT,
}

_TEMPORAL_CLAUSE_LOGIC_SEMANTICS = {
    "horizon_steps_inclusive": True,
    "stepless_quantification": "forall_steps_0_to_horizon",
    "implication_direction": "ante_implies_cons",
}

_TEMPORAL_CLAUSE_LOGIC_CLAUSE_LITERAL = {
    "var": "a",
    "negated": False,
    "step": 0,
}

# ---------------------------------------------------------------------------
# Parametrized guard
# ---------------------------------------------------------------------------

_CASES = [
    pytest.param(PairExclusionSpec, _PAIR_EXCLUSION_AUTHORING, id="PairExclusionSpec"),
    pytest.param(CertifiedPuzzleSpec, _PAIR_EXCLUSION_CERTIFIED, id="CertifiedPuzzleSpec"),
    pytest.param(
        PairExclusionSemantics,
        _PAIR_EXCLUSION_SEMANTICS,
        id="PairExclusionSemantics",
    ),
    pytest.param(
        WitnessStep,
        _PAIR_EXCLUSION_WITNESS_STEP,
        id="WitnessStep",
    ),
    pytest.param(
        PuzzleGrade,
        _PAIR_EXCLUSION_PUZZLE_GRADE,
        id="PuzzleGrade",
    ),
    pytest.param(
        PairExclusionUnsatCertificate,
        _PAIR_EXCLUSION_UNSAT_CERT,
        id="PairExclusionUnsatCertificate",
    ),
    pytest.param(
        StructuralOptimalityCertificate,
        _PAIR_EXCLUSION_STRUCTURAL_OPT_CERT,
        id="StructuralOptimalityCertificate",
    ),
    pytest.param(
        ComputationalOptimalityCertificate,
        _PAIR_EXCLUSION_COMPUTATIONAL_OPT_CERT,
        id="ComputationalOptimalityCertificate",
    ),
    pytest.param(
        BFSFrontierOptimalityCertificate,
        _PAIR_EXCLUSION_BFS_FRONTIER_OPT_CERT,
        id="BFSFrontierOptimalityCertificate",
    ),
    pytest.param(
        PairExclusionUnitResult,
        _PAIR_EXCLUSION_UNIT_RESULT_SAT,
        id="PairExclusionUnitResult-SAT",
    ),
    pytest.param(
        PairExclusionUnitResult,
        _PAIR_EXCLUSION_UNIT_RESULT_UNSAT,
        id="PairExclusionUnitResult-UNSAT",
    ),
    pytest.param(StepPrecedenceSpec, _STEP_PRECEDENCE_AUTHORING, id="StepPrecedenceSpec"),
    pytest.param(
        CertifiedStepPrecedenceSpec,
        _STEP_PRECEDENCE_CERTIFIED,
        id="CertifiedStepPrecedenceSpec",
    ),
    pytest.param(
        StepPrecedenceSemantics,
        _STEP_PRECEDENCE_SEMANTICS,
        id="StepPrecedenceSemantics",
    ),
    pytest.param(
        StepPrecedenceUnsatCertificate,
        _STEP_PRECEDENCE_UNSAT_CERT,
        id="StepPrecedenceUnsatCertificate",
    ),
    pytest.param(
        StepPrecedenceUnitResult,
        _STEP_PRECEDENCE_UNIT_RESULT_SAT,
        id="StepPrecedenceUnitResult-SAT",
    ),
    pytest.param(
        StepPrecedenceUnitResult,
        _STEP_PRECEDENCE_UNIT_RESULT_UNSAT,
        id="StepPrecedenceUnitResult-UNSAT",
    ),
    pytest.param(
        CriticalPathSchedulingSpec,
        _CRITICAL_PATH_SCHEDULING_AUTHORING,
        id="CriticalPathSchedulingSpec",
    ),
    pytest.param(
        CertifiedCriticalPathSchedulingSpec,
        _CRITICAL_PATH_SCHEDULING_CERTIFIED,
        id="CertifiedCriticalPathSchedulingSpec",
    ),
    pytest.param(
        CriticalPathSchedulingSemantics,
        _CRITICAL_PATH_SCHEDULING_SEMANTICS,
        id="CriticalPathSchedulingSemantics",
    ),
    pytest.param(
        UnsatTwinSpec,
        _CRITICAL_PATH_SCHEDULING_UNSAT_TWIN,
        id="UnsatTwinSpec",
    ),
    pytest.param(
        WeightedExclusionSpec,
        _WEIGHTED_EXCLUSION_AUTHORING,
        id="WeightedExclusionSpec",
    ),
    pytest.param(
        WeightedExclusionSemantics,
        _WEIGHTED_EXCLUSION_SEMANTICS,
        id="WeightedExclusionSemantics",
    ),
    pytest.param(
        CertifiedWeightedExclusionSpec,
        _WEIGHTED_EXCLUSION_CERTIFIED_SAT,
        id="CertifiedWeightedExclusionSpec-SAT",
    ),
    pytest.param(
        CertifiedWeightedExclusionSpec,
        _WEIGHTED_EXCLUSION_CERTIFIED_UNSAT,
        id="CertifiedWeightedExclusionSpec-UNSAT",
    ),
    pytest.param(
        MinCutUnsatCertificate,
        _WEIGHTED_EXCLUSION_UNSAT_CERT,
        id="MinCutUnsatCertificate",
    ),
    pytest.param(
        WeightedExclusionSatCertificate,
        _WEIGHTED_EXCLUSION_SAT_CERT,
        id="WeightedExclusionSatCertificate",
    ),
    pytest.param(
        WeightedExclusionUnitResult,
        _WEIGHTED_EXCLUSION_UNIT_RESULT,
        id="WeightedExclusionUnitResult-SAT",
    ),
    pytest.param(
        WeightedExclusionUnitResult,
        _WEIGHTED_EXCLUSION_UNIT_RESULT_UNSAT,
        id="WeightedExclusionUnitResult-UNSAT",
    ),
    pytest.param(
        TemporalClauseLogicSemantics,
        _TEMPORAL_CLAUSE_LOGIC_SEMANTICS,
        id="TemporalClauseLogicSemantics",
    ),
    pytest.param(
        ClauseLiteral,
        _TEMPORAL_CLAUSE_LOGIC_CLAUSE_LITERAL,
        id="ClauseLiteral",
    ),
    pytest.param(
        ImplicationClause,
        _TEMPORAL_CLAUSE_LOGIC_IMPLICATION,
        id="ImplicationClause",
    ),
    pytest.param(
        DisjunctionClause,
        _TEMPORAL_CLAUSE_LOGIC_DISJUNCTION,
        id="DisjunctionClause",
    ),
    pytest.param(
        TemporalClauseLogicSatCertificate,
        _TEMPORAL_CLAUSE_LOGIC_SAT_CERT,
        id="TemporalClauseLogicSatCertificate",
    ),
    pytest.param(
        TemporalClauseLogicUnsatCertificate,
        _TEMPORAL_CLAUSE_LOGIC_UNSAT_CERT,
        id="TemporalClauseLogicUnsatCertificate",
    ),
    pytest.param(
        TemporalClauseLogicSpec,
        _TEMPORAL_CLAUSE_LOGIC_AUTHORING,
        id="TemporalClauseLogicSpec",
    ),
    pytest.param(
        CertifiedTemporalClauseLogicSpec,
        _TEMPORAL_CLAUSE_LOGIC_CERTIFIED_SAT,
        id="CertifiedTemporalClauseLogicSpec-SAT",
    ),
    pytest.param(
        CertifiedTemporalClauseLogicSpec,
        _TEMPORAL_CLAUSE_LOGIC_CERTIFIED_UNSAT,
        id="CertifiedTemporalClauseLogicSpec-UNSAT",
    ),
    pytest.param(
        TemporalClauseLogicUnitResult,
        _TEMPORAL_CLAUSE_LOGIC_UNIT_RESULT_SAT,
        id="TemporalClauseLogicUnitResult-SAT",
    ),
    pytest.param(
        TemporalClauseLogicUnitResult,
        _TEMPORAL_CLAUSE_LOGIC_UNIT_RESULT_UNSAT,
        id="TemporalClauseLogicUnitResult-UNSAT",
    ),
    pytest.param(
        VertexCoverSatCertificate,
        _BIPARTITE_VERTEX_COVER_SAT_CERT,
        id="VertexCoverSatCertificate",
    ),
    pytest.param(
        MatchingUnsatCertificate,
        _BIPARTITE_VERTEX_COVER_UNSAT_CERT,
        id="MatchingUnsatCertificate",
    ),
    pytest.param(
        BipartiteVertexCoverSpec,
        _BIPARTITE_VERTEX_COVER_AUTHORING,
        id="BipartiteVertexCoverSpec",
    ),
    pytest.param(
        CertifiedBipartiteVertexCoverSpec,
        _BIPARTITE_VERTEX_COVER_CERTIFIED_SAT,
        id="CertifiedBipartiteVertexCoverSpec-SAT",
    ),
    pytest.param(
        CertifiedBipartiteVertexCoverSpec,
        _BIPARTITE_VERTEX_COVER_CERTIFIED_UNSAT,
        id="CertifiedBipartiteVertexCoverSpec-UNSAT",
    ),
    pytest.param(
        BipartiteVertexCoverUnitResult,
        _BIPARTITE_VERTEX_COVER_UNIT_RESULT_SAT,
        id="BipartiteVertexCoverUnitResult-SAT",
    ),
    pytest.param(
        BipartiteVertexCoverUnitResult,
        _BIPARTITE_VERTEX_COVER_UNIT_RESULT_UNSAT,
        id="BipartiteVertexCoverUnitResult-UNSAT",
    ),
    pytest.param(
        ParallelWorkflowCoverSatCertificate,
        _PARALLEL_WORKFLOW_COVER_SAT_CERT,
        id="ParallelWorkflowCoverSatCertificate",
    ),
    pytest.param(
        UnsatAntichainCertificate,
        _PARALLEL_WORKFLOW_COVER_UNSAT_ANTICHAIN_CERT,
        id="UnsatAntichainCertificate",
    ),
    pytest.param(
        UnsatCycleCertificate,
        _PARALLEL_WORKFLOW_COVER_UNSAT_CYCLE_CERT,
        id="UnsatCycleCertificate",
    ),
    pytest.param(
        ParallelWorkflowCoverSpec,
        _PARALLEL_WORKFLOW_COVER_AUTHORING,
        id="ParallelWorkflowCoverSpec",
    ),
    pytest.param(
        CertifiedParallelWorkflowCoverSpec,
        _PARALLEL_WORKFLOW_COVER_CERTIFIED_SAT,
        id="CertifiedParallelWorkflowCoverSpec-SAT",
    ),
    pytest.param(
        CertifiedParallelWorkflowCoverSpec,
        _PARALLEL_WORKFLOW_COVER_CERTIFIED_UNSAT_ANTICHAIN,
        id="CertifiedParallelWorkflowCoverSpec-UNSAT-Antichain",
    ),
    pytest.param(
        CertifiedParallelWorkflowCoverSpec,
        _PARALLEL_WORKFLOW_COVER_CERTIFIED_UNSAT_CYCLE,
        id="CertifiedParallelWorkflowCoverSpec-UNSAT-Cycle",
    ),
    pytest.param(
        ParallelWorkflowCoverUnitResult,
        _PARALLEL_WORKFLOW_COVER_UNIT_RESULT_SAT,
        id="ParallelWorkflowCoverUnitResult-SAT",
    ),
    pytest.param(
        ParallelWorkflowCoverUnitResult,
        _PARALLEL_WORKFLOW_COVER_UNIT_RESULT_UNSAT_ANTICHAIN,
        id="ParallelWorkflowCoverUnitResult-UNSAT-Antichain",
    ),
    pytest.param(
        ParallelWorkflowCoverUnitResult,
        _PARALLEL_WORKFLOW_COVER_UNIT_RESULT_UNSAT_CYCLE,
        id="ParallelWorkflowCoverUnitResult-UNSAT-Cycle",
    ),
    pytest.param(
        BinaryClauseLogicSpec,
        _BINARY_CLAUSE_LOGIC_AUTHORING,
        id="BinaryClauseLogicSpec",
    ),
    pytest.param(
        CertifiedBinaryClauseLogicSpec,
        _BINARY_CLAUSE_LOGIC_CERTIFIED_SAT,
        id="CertifiedBinaryClauseLogicSpec-SAT",
    ),
    pytest.param(
        CertifiedBinaryClauseLogicSpec,
        _BINARY_CLAUSE_LOGIC_CERTIFIED_UNSAT,
        id="CertifiedBinaryClauseLogicSpec-UNSAT",
    ),
    pytest.param(
        BinaryClauseLogicUnitResult,
        _BINARY_CLAUSE_LOGIC_UNIT_RESULT_SAT,
        id="BinaryClauseLogicUnitResult-SAT",
    ),
    pytest.param(
        BinaryClauseLogicUnitResult,
        _BINARY_CLAUSE_LOGIC_UNIT_RESULT_UNSAT,
        id="BinaryClauseLogicUnitResult-UNSAT",
    ),
    pytest.param(
        MacroDAGEdge,
        {
            "from": "u1:T1.2.Min_solution_steps",
            "to": "u2:T2.2a.deadline",
            "scale": 1,
            "offset": 0,
            "causal_primitive": "TIME_CONSUMPTION",
        },
        id="MacroDAGEdge",
    ),
    pytest.param(
        CertifiedMacroDAGSpec,
        {
            "format": "macro_dag",
            "sat": True,
            "twin_path": None,
            "edges": [
                {
                    "from": "u1:T3.1.True_count",
                    "to": "u2:T1.1.k",
                    "scale": 1,
                    "offset": 0,
                    "causal_primitive": "CAPACITY_ALLOCATION",
                }
            ],
            "unit_specs": {
                "u1:T3.1": _BINARY_CLAUSE_LOGIC_AUTHORING,
                "u2:T1.1": _BIPARTITE_VERTEX_COVER_AUTHORING,
            },
            "formal_records": {
                "u1:T3.1": _BINARY_CLAUSE_LOGIC_UNIT_RESULT_SAT,
                "u2:T1.1": _BIPARTITE_VERTEX_COVER_UNIT_RESULT_SAT,
            },
        },
        id="CertifiedMacroDAGSpec",
    ),
]


@pytest.mark.parametrize("model_cls,raw", _CASES)
def test_model_validator_returns_self(model_cls, raw):
    result = model_cls.model_validate(raw)
    assert result is not None, (
        f"{model_cls.__name__}.model_validate() returned None; "
        "check that every @model_validator(mode='after') ends with 'return self'"
    )
    assert isinstance(result, model_cls)
