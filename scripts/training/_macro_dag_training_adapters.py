"""Training-mode skeleton adapters for MacroDAG curriculum synthesis."""

from __future__ import annotations

import copy
import random
from collections.abc import Callable
from pathlib import Path
from typing import Any

import networkx as nx

from generators.parallel_workflow_cover.backward_synthesizer import (
    synthesize as _synthesize_parallel_workflow_cover,
)
from theories.parallel_workflow_cover.solver import ParallelWorkflowCoverTheory

_PARALLEL_WORKFLOW_THEORY = ParallelWorkflowCoverTheory()

# Verified unique-antichain 8-node poset: alpha=3, U_triv=4, L_triv=2, unique A={1, 2, 4}.
_HOURGLASS_WORKFLOW_BASE: tuple[tuple[int, int], ...] = (
    (0, 2),
    (2, 6),
    (2, 7),
    (1, 3),
    (3, 6),
    (3, 7),
    (0, 4),
    (4, 6),
    (0, 5),
    (1, 5),
    (5, 6),
    (2, 3),
    (2, 5),
    (4, 5),
    (0, 7),
)
_HOURGLASS_WORKFLOW_OPT: tuple[tuple[int, int], ...] = (
    (0, 1),
    (0, 3),
    (0, 6),
    (1, 6),
    (1, 7),
)


def _clamp_range(
    bounds: tuple[int, int],
    *,
    lo_cap: int | None = None,
    hi_cap: int | None = None,
) -> tuple[int, int]:
    """Clamp an inclusive (lo, hi) range to [lo_cap, hi_cap], preserving lo <= hi."""
    lo, hi = bounds
    if lo_cap is not None:
        lo = max(lo, lo_cap)
        hi = max(hi, lo_cap)
    if hi_cap is not None:
        lo = min(lo, hi_cap)
        hi = min(hi, hi_cap)
    if lo > hi:
        lo = hi
    return lo, hi


def _make_unique_t31_spec(
    n_props: int,
    true_count: int,
    rng: random.Random,
) -> dict[str, Any]:
    """Build a randomized binary_clause_logic spec with unique model and exact True_count."""
    if not (0 <= true_count <= n_props):
        raise ValueError(f"true_count={true_count} out of bounds for n_props={n_props}")
    props = [f"prop_{i}" for i in range(n_props)]
    shuffled_for_truth = list(props)
    rng.shuffle(shuffled_for_truth)
    true_vars = set(shuffled_for_truth[:true_count])
    target = {prop: (prop in true_vars) for prop in props}

    order = list(props)
    rng.shuffle(order)
    n_roots = rng.randint(1, min(2, n_props))
    forced = order[:n_roots]
    clauses: list[dict[str, Any]] = [
        {"type": "assertion", "lit": {"var": var, "negated": not target[var]}}
        for var in forced
    ]
    for var in order[n_roots:]:
        anchor = rng.choice(forced)
        if rng.random() < 0.5:
            clauses.append(
                {
                    "type": "implication",
                    "ante": {"var": anchor, "negated": not target[anchor]},
                    "cons": {"var": var, "negated": not target[var]},
                }
            )
        else:
            clauses.append(
                {
                    "type": "disjunction",
                    "literals": [
                        {"var": anchor, "negated": target[anchor]},
                        {"var": var, "negated": not target[var]},
                    ],
                }
            )
        forced.append(var)
    return {
        "theory": "binary_clause_logic",
        "propositions": props,
        "clauses": clauses,
    }


def _add_undirected_edge(
    edges: list[list[str]],
    seen: set[tuple[str, str]],
    u: str,
    v: str,
) -> None:
    """Append undirected edge [u, v] if not already in seen."""
    key = (u, v) if u <= v else (v, u)
    if key not in seen:
        seen.add(key)
        edges.append([u, v])


def _make_unique_bipartite_parts(
    n_left: int,
    n_right: int,
    a: int,
    b: int,
    rng: random.Random,
    k_val: int,
) -> tuple[dict[str, Any], list[str], list[str], list[str], list[str]]:
    """Build a connected bipartite graph with strictly unique min vertex cover of size a+b."""
    verts = [f"v{i}" for i in range(n_left + n_right)]
    shuffled = list(verts)
    rng.shuffle(shuffled)
    left = shuffled[:n_left]
    right = shuffled[n_left:]
    l_cov, l_free = left[:a], left[a:]
    r_cov, r_free = right[:b], right[b:]

    edges: list[list[str]] = []
    seen: set[tuple[str, str]] = set()
    r_idx = 0
    for u in l_cov:
        _add_undirected_edge(edges, seen, u, r_free[r_idx])
        _add_undirected_edge(edges, seen, u, r_free[r_idx + 1])
        r_idx += 2
    for r_extra in r_free[2 * a :]:
        _add_undirected_edge(edges, seen, rng.choice(l_cov), r_extra)

    l_idx = 0
    for v in r_cov:
        _add_undirected_edge(edges, seen, l_free[l_idx], v)
        _add_undirected_edge(edges, seen, l_free[l_idx + 1], v)
        l_idx += 2
    for l_extra in l_free[2 * b :]:
        _add_undirected_edge(edges, seen, l_extra, rng.choice(r_cov))

    for idx, u in enumerate(l_cov):
        _add_undirected_edge(edges, seen, u, r_cov[idx % len(r_cov)])
    for idx, v in enumerate(r_cov):
        _add_undirected_edge(edges, seen, l_cov[idx % len(l_cov)], v)
    for u in l_cov:
        for v in r_cov[:-1]:
            if rng.random() < 0.35:
                _add_undirected_edge(edges, seen, u, v)

    spec: dict[str, Any] = {
        "theory": "bipartite_vertex_cover",
        "vertices": verts,
        "edges": edges,
        "k": k_val,
    }
    return spec, l_cov, r_cov, l_free, r_free


def _add_random_dag_edges(
    entities: list[str],
    fixed_edges: list[list[str]],
    protected: set[str],
    rng: random.Random,
    prob: float,
) -> list[list[str]]:
    """Extend fixed_edges into a randomized DAG without adding edges inside protected."""
    graph: nx.DiGraph[str] = nx.DiGraph()
    graph.add_nodes_from(entities)
    graph.add_edges_from((e[0], e[1]) for e in fixed_edges)
    topo = list(nx.topological_sort(graph))
    edges = [list(e) for e in fixed_edges]
    seen = {(e[0], e[1]) for e in edges}
    for idx_i, u in enumerate(topo):
        for v in topo[idx_i + 1 :]:
            if u in protected and v in protected:
                continue
            if (u, v) not in seen and rng.random() < prob:
                seen.add((u, v))
                edges.append([u, v])
    return edges


def _sample_workflow_cover_with_headroom(
    entities: list[str],
    base_edges: tuple[tuple[int, int], ...],
    anchor_indices: tuple[int, int, int],
    rng: random.Random,
    *,
    opt_edges: tuple[tuple[int, int], ...] = (),
) -> tuple[dict[str, Any], list[str]]:
    """Sample a role permutation of a unique-antichain poset preserving U_triv >= 4."""
    for _ in range(500):
        perm = list(entities)
        rng.shuffle(perm)
        extra = [e for e in opt_edges if rng.random() < 0.4]
        deps = [[perm[i], perm[j]] for i, j in (*base_edges, *extra)]
        spec: dict[str, Any] = {
            "theory": "parallel_workflow_cover",
            "entities": entities,
            "dependencies": deps,
            "workers": 3,
        }
        if _PARALLEL_WORKFLOW_THEORY.trivial_sat_bound(spec) >= 4:
            return spec, [perm[idx] for idx in anchor_indices]

    perm = sorted(entities, key=str)
    deps = [[perm[i], perm[j]] for i, j in base_edges]
    fallback: dict[str, Any] = {
        "theory": "parallel_workflow_cover",
        "entities": entities,
        "dependencies": deps,
        "workers": 3,
    }
    return fallback, [perm[idx] for idx in anchor_indices]


def _adapt_antichain_t22b_t12(
    sk: dict[str, Any],
    _rng: random.Random,
    slack_range: tuple[int, int],
    deficit_range: tuple[int, int],
) -> tuple[tuple[int, int], tuple[int, int]]:
    params = sk["units"]["u2:T1.2"]["synthesizer_params"]
    params["target_tau"] = 3
    params["n_objects"] = 10
    params["budget"] = 1000
    # UNSAT source u1:T2.2b targets n=2, which with check_nontriviality=True supports slack <= 1
    # (so SAT x_sat=3 and UNSAT x_unsat=2 give self_slack=1, requiring eff_slack=(0, 0)).
    return (
        _clamp_range(slack_range, lo_cap=0, hi_cap=0),
        _clamp_range(deficit_range, lo_cap=1, hi_cap=1),
    )


def _adapt_antichain_cover(
    sk: dict[str, Any],
    _rng: random.Random,
    slack_range: tuple[int, int],
    deficit_range: tuple[int, int],
) -> tuple[tuple[int, int], tuple[int, int]]:
    sk["unsat_pattern"] = "upstream_induced"
    sk["unsat_target_unit"] = "u2:T1.1"
    params = sk["units"]["u3:T1.2"]["synthesizer_params"]
    params["n_objects"] = 10
    params["budget"] = 1000
    return (
        _clamp_range(slack_range, lo_cap=0, hi_cap=1),
        _clamp_range(deficit_range, lo_cap=1, hi_cap=1),
    )


def _adapt_budget_t12_t22a(
    sk: dict[str, Any],
    _rng: random.Random,
    slack_range: tuple[int, int],
    deficit_range: tuple[int, int],
) -> tuple[tuple[int, int], tuple[int, int]]:
    sk["edges"][0]["offset"] = 14
    sk["units"]["u1:T1.2"]["synthesizer_params"] = {
        "target_tau": 3,
        "n_objects": 10,
        "budget": 600,
    }
    sk["units"]["u2:T2.2a"]["synthesizer_params"] = {
        "target_n": 7,
        "duration_range": [1, 3],
        "target_critical_path_min": 7,
        "target_critical_path_max": 7,
        "budget": 500,
    }
    return (
        _clamp_range(slack_range, lo_cap=0, hi_cap=0),
        _clamp_range(deficit_range, lo_cap=1, hi_cap=2),
    )


def _adapt_proposition_count_t31_t22b(
    sk: dict[str, Any],
    rng: random.Random,
    slack_range: tuple[int, int],
    deficit_range: tuple[int, int],
) -> tuple[tuple[int, int], tuple[int, int]]:
    s_lo, s_hi = _clamp_range(slack_range, lo_cap=0, hi_cap=1)
    slack_val = rng.randint(s_lo, s_hi)
    n_props = rng.randint(6, 8)
    sk["units"]["u1:T3.1"]["fixed_spec"] = _make_unique_t31_spec(
        n_props, 3 + slack_val, rng
    )
    sk["units"]["u1:T3.1"]["fixed_spec_unsat"] = _make_unique_t31_spec(
        n_props, 2, rng
    )
    sk["units"]["u2:T2.2b"]["synthesizer_params"] = {
        "n": 8,
        "target_antichain_size": 3,
    }
    return (slack_val, slack_val), _clamp_range(deficit_range, lo_cap=1, hi_cap=1)


def _adapt_budget_t31_t22b(
    sk: dict[str, Any],
    rng: random.Random,
    slack_range: tuple[int, int],
    deficit_range: tuple[int, int],
) -> tuple[tuple[int, int], tuple[int, int]]:
    s_lo, s_hi = _clamp_range(slack_range, lo_cap=0, hi_cap=1)
    slack_val = rng.randint(s_lo, s_hi)
    n_props = rng.randint(6, 8)
    sk["edges"][0]["offset"] = 7
    sk["units"]["u1:T3.1"]["fixed_spec"] = _make_unique_t31_spec(
        n_props, 7 - (3 + slack_val), rng
    )
    sk["units"]["u1:T3.1"]["fixed_spec_unsat"] = _make_unique_t31_spec(
        n_props, 7 - 2, rng
    )
    sk["units"]["u2:T2.2b"]["synthesizer_params"] = {
        "n": 8,
        "target_antichain_size": 3,
    }
    return (slack_val, slack_val), _clamp_range(deficit_range, lo_cap=1, hi_cap=1)


def _adapt_fan_out_t31_t11_t22b(
    sk: dict[str, Any],
    rng: random.Random,
    slack_range: tuple[int, int],
    deficit_range: tuple[int, int],
) -> tuple[tuple[int, int], tuple[int, int]]:
    n_props = rng.randint(5, 7)
    sk["units"]["u1:T3.1"]["fixed_spec"] = _make_unique_t31_spec(n_props, 3, rng)
    sk["units"]["u1:T3.1"]["fixed_spec_unsat"] = _make_unique_t31_spec(n_props, 2, rng)
    sk["units"]["u2:T1.1"]["synthesizer_params"] = {"target_tau": 3}
    # Sibling u3 receives workers=3 on UNSAT twin, requiring U_triv=4 (> 3) at alpha=2.
    workflow_spec = _synthesize_parallel_workflow_cover(
        n=7,
        target_antichain_size=2,
        slack=1,
        deficit=1,
        check_nontriviality=True,
        seed=rng.randint(0, 2**31 - 1),
    )
    if workflow_spec is None:
        raise RuntimeError("Failed to synthesize U_triv=4 sink for fan_out_t31_t11_t22b")
    workflow_clean = {
        k: workflow_spec[k] for k in ("theory", "entities", "dependencies", "workers")
    }
    sk["units"]["u3:T2.2b"] = {
        "fixed_spec": workflow_clean,
        "fixed_spec_unsat": copy.deepcopy(workflow_clean),
    }
    return (
        _clamp_range(slack_range, lo_cap=0, hi_cap=0),
        _clamp_range(deficit_range, lo_cap=1, hi_cap=1),
    )


def _adapt_diamond_t22b_t11_t21_t22a(
    sk: dict[str, Any],
    rng: random.Random,
    slack_range: tuple[int, int],
    deficit_range: tuple[int, int],
) -> tuple[tuple[int, int], tuple[int, int]]:
    ents = [f"task_{i}" for i in range(8)]
    spec_sat, a_sat = _sample_workflow_cover_with_headroom(
        ents,
        _HOURGLASS_WORKFLOW_BASE,
        (1, 2, 4),
        rng,
        opt_edges=_HOURGLASS_WORKFLOW_OPT,
    )
    spec_unsat, a_unsat = spec_sat, a_sat
    for _ in range(200):
        cand_spec, cand_anchor = _sample_workflow_cover_with_headroom(
            ents,
            _HOURGLASS_WORKFLOW_BASE,
            (1, 2, 4),
            rng,
            opt_edges=_HOURGLASS_WORKFLOW_OPT,
        )
        if len(set(a_sat) & set(cand_anchor)) <= 1:
            spec_unsat, a_unsat = cand_spec, cand_anchor
            break

    sk["units"]["u1:T2.2b"] = {
        "fixed_spec": spec_sat,
        "fixed_spec_unsat": spec_unsat,
    }
    cover_spec, l_cov, r_cov, _, _ = _make_unique_bipartite_parts(5, 5, 2, 1, rng, 3)
    sk["units"]["u2:T1.1"] = {
        "fixed_spec": cover_spec,
        "fixed_spec_unsat": copy.deepcopy(cover_spec),
    }

    u3_fixed = [[a_sat[0], a_sat[1]], [a_sat[1], a_sat[2]]]
    non_sat_u = [x for x in a_unsat if x not in a_sat]
    if len(non_sat_u) >= 2:
        u3_fixed.append([non_sat_u[0], non_sat_u[1]])
    u3_edges = _add_random_dag_edges(
        ents, u3_fixed, set(a_sat) | set(a_unsat), rng, prob=0.25
    )
    u3_spec: dict[str, Any] = {
        "theory": "step_precedence",
        "entities": ents,
        "dependencies": u3_edges,
    }
    sk["units"]["u3:T2.1"] = {
        "fixed_spec": u3_spec,
        "fixed_spec_unsat": copy.deepcopy(u3_spec),
    }

    cover = list(l_cov + r_cov)
    rng.shuffle(cover)
    u4_fixed = [[cover[0], cover[1]]]
    if rng.random() < 0.5:
        u4_fixed.append([cover[0], cover[2]])
    verts = cover_spec["vertices"]
    u4_edges = _add_random_dag_edges(verts, u4_fixed, set(cover), rng, prob=0.25)
    durs = {v: (1 if v in cover else rng.randint(1, 3)) for v in verts}
    u4_spec: dict[str, Any] = {
        "theory": "critical_path_scheduling",
        "entities": verts,
        "dependencies": u4_edges,
        "durations": durs,
        "deadline": 2,
    }
    sk["units"]["u4:T2.2a"] = {
        "fixed_spec": u4_spec,
        "fixed_spec_unsat": copy.deepcopy(u4_spec),
    }
    return (
        _clamp_range(slack_range, lo_cap=0, hi_cap=0),
        _clamp_range(deficit_range, lo_cap=1, hi_cap=1),
    )


def _adapt_skip_t11_t21_t22a(
    sk: dict[str, Any],
    rng: random.Random,
    slack_range: tuple[int, int],
    deficit_range: tuple[int, int],
) -> tuple[tuple[int, int], tuple[int, int]]:
    cover_sat, l_cov, r_cov, l_free, _ = _make_unique_bipartite_parts(8, 7, 2, 3, rng, 5)
    verts = cover_sat["vertices"]
    drop_r = r_cov[-1]
    dropped_leaves = {l_free[4], l_free[5]}
    edges_unsat = [
        e
        for e in cover_sat["edges"]
        if not (drop_r in e and (e[0] in dropped_leaves or e[1] in dropped_leaves))
    ]
    seen_u = {(min(e[0], e[1]), max(e[0], e[1])) for e in edges_unsat}
    _add_undirected_edge(edges_unsat, seen_u, l_free[4], r_cov[0])
    _add_undirected_edge(edges_unsat, seen_u, l_free[5], r_cov[0])
    cover_unsat: dict[str, Any] = {
        "theory": "bipartite_vertex_cover",
        "vertices": list(verts),
        "edges": edges_unsat,
        "k": 5,
    }
    sk["units"]["u1:T1.1"] = {
        "fixed_spec": cover_sat,
        "fixed_spec_unsat": cover_unsat,
    }

    cov_unsat = list(l_cov + r_cov[:-1])
    rng.shuffle(cov_unsat)
    cov_sat_set = set(cov_unsat) | {drop_r}
    u2_fixed = [
        [cov_unsat[0], cov_unsat[1]],
        [cov_unsat[1], cov_unsat[2]],
        [cov_unsat[2], cov_unsat[3]],
        [cov_unsat[3], drop_r],
    ]
    u2_edges = _add_random_dag_edges(verts, u2_fixed, cov_sat_set, rng, prob=0.2)
    u2_spec: dict[str, Any] = {
        "theory": "step_precedence",
        "entities": list(verts),
        "dependencies": u2_edges,
    }
    sk["units"]["u2:T2.1"] = {
        "fixed_spec": u2_spec,
        "fixed_spec_unsat": copy.deepcopy(u2_spec),
    }

    dur_combos = (
        (2, 3, 2, 2),
        (3, 2, 2, 2),
        (3, 3, 2, 1),
        (1, 3, 2, 3),
        (2, 2, 3, 2),
    )
    picked_durs = rng.choice(dur_combos)
    durs = {v: rng.randint(1, 3) for v in verts}
    for ent, dur_val in zip(cov_unsat, picked_durs, strict=True):
        durs[ent] = dur_val
    u3_fixed = [
        [cov_unsat[0], cov_unsat[1]],
        [cov_unsat[1], cov_unsat[2]],
        [cov_unsat[2], cov_unsat[3]],
    ]
    if rng.random() < 0.5:
        u3_fixed.append([cov_unsat[0], drop_r])
    u3_edges = _add_random_dag_edges(verts, u3_fixed, cov_sat_set, rng, prob=0.2)
    u3_spec: dict[str, Any] = {
        "theory": "critical_path_scheduling",
        "entities": list(verts),
        "dependencies": u3_edges,
        "durations": durs,
        "deadline": 9,
    }
    sk["units"]["u3:T2.2a"] = {
        "fixed_spec": u3_spec,
        "fixed_spec_unsat": copy.deepcopy(u3_spec),
    }
    return (
        _clamp_range(slack_range, lo_cap=0, hi_cap=0),
        _clamp_range(deficit_range, lo_cap=1, hi_cap=1),
    )


def _adapt_n_shape_t22b_t11_t22a_t12b(
    sk: dict[str, Any],
    rng: random.Random,
    slack_range: tuple[int, int],
    deficit_range: tuple[int, int],
) -> tuple[tuple[int, int], tuple[int, int]]:
    workflow_sub = _synthesize_parallel_workflow_cover(
        n=7,
        target_antichain_size=3,
        slack=1,
        deficit=1,
        check_nontriviality=True,
        seed=rng.randint(0, 2**31 - 1),
    )
    if workflow_sub is None:
        raise RuntimeError("Failed to synthesize n_shape sub-poset")
    n_sub = len(workflow_sub["entities"])
    n_tot = n_sub + rng.randint(2, 3)
    ents = [f"step_{i}" for i in range(n_tot)]
    shuffled = list(ents)
    rng.shuffle(shuffled)
    crit_ents = shuffled[:n_sub]
    non_crit = shuffled[n_sub:]

    u1_fixed = [[crit_ents[i], crit_ents[i + 1]] for i in range(n_sub - 1)]
    u1_durs = {ent: (rng.randint(2, 3) if ent in crit_ents else 1) for ent in ents}
    crit_total = sum(u1_durs[ent] for ent in crit_ents)
    u1_edges = list(u1_fixed)
    for nc in non_crit:
        if rng.random() < 0.5:
            u1_edges.append([crit_ents[0], nc])
        else:
            u1_edges.append([nc, crit_ents[-1]])
    u1_spec: dict[str, Any] = {
        "theory": "critical_path_scheduling",
        "entities": ents,
        "dependencies": u1_edges,
        "durations": u1_durs,
        "deadline": crit_total,
    }
    sk["units"]["u1:T2.2a"] = {
        "fixed_spec": u1_spec,
        "fixed_spec_unsat": copy.deepcopy(u1_spec),
    }

    pmap = dict(zip(workflow_sub["entities"], crit_ents, strict=True))
    u3_fixed = [[pmap[u], pmap[v]] for u, v in workflow_sub["dependencies"]]
    u3_edges = _add_random_dag_edges(ents, u3_fixed, set(crit_ents), rng, prob=0.2)
    u3_spec: dict[str, Any] = {
        "theory": "parallel_workflow_cover",
        "entities": list(ents),
        "dependencies": u3_edges,
        "workers": 3,
    }
    sk["units"]["u3:T2.2b"] = {
        "fixed_spec": u3_spec,
        "fixed_spec_unsat": copy.deepcopy(u3_spec),
    }
    sk["units"]["u2:T1.1"]["synthesizer_params"] = {}
    sk["units"]["u4:T1.2b"]["synthesizer_params"] = {"target_cut_weight": 2}
    return (
        _clamp_range(slack_range, lo_cap=0, hi_cap=1),
        _clamp_range(deficit_range, lo_cap=1, hi_cap=1),
    )


def _adapt_hourglass_t31_t11_t22b_t22a_t12b(
    sk: dict[str, Any],
    rng: random.Random,
    slack_range: tuple[int, int],
    deficit_range: tuple[int, int],
) -> tuple[tuple[int, int], tuple[int, int]]:
    n_props = rng.randint(5, 7)
    sk["units"]["u1:T3.1"]["fixed_spec"] = _make_unique_t31_spec(n_props, 3, rng)
    sk["units"]["u1:T3.1"]["fixed_spec_unsat"] = _make_unique_t31_spec(n_props, 2, rng)

    # 8 active cover vertices are required so u3 has unique alpha=3, U_triv=4, L_triv=2.
    cover_spec, l_cov, r_cov, _, _ = _make_unique_bipartite_parts(12, 12, 4, 4, rng, 8)
    sk["units"]["u2:T1.1"] = {
        "fixed_spec": cover_spec,
        "fixed_spec_unsat": copy.deepcopy(cover_spec),
    }
    verts = cover_spec["vertices"]
    cover = sorted(l_cov + r_cov, key=lambda name: int(name[1:]))

    sub_spec, anti = _sample_workflow_cover_with_headroom(
        cover,
        _HOURGLASS_WORKFLOW_BASE,
        (1, 2, 4),
        rng,
        opt_edges=_HOURGLASS_WORKFLOW_OPT,
    )
    u3_edges = _add_random_dag_edges(
        verts, sub_spec["dependencies"], set(cover), rng, prob=0.15
    )
    u3_spec: dict[str, Any] = {
        "theory": "parallel_workflow_cover",
        "entities": list(verts),
        "dependencies": u3_edges,
        "workers": 3,
    }
    sk["units"]["u3:T2.2b"] = {
        "fixed_spec": u3_spec,
        "fixed_spec_unsat": copy.deepcopy(u3_spec),
    }

    rng.shuffle(anti)
    u4_fixed = [[anti[0], anti[1]]]
    durs = {v: rng.randint(1, 3) for v in verts}
    durs[anti[2]] = min(durs[anti[2]], durs[anti[0]] + durs[anti[1]])
    crit_anti = durs[anti[0]] + durs[anti[1]]
    u4_edges = _add_random_dag_edges(verts, u4_fixed, set(anti), rng, prob=0.15)
    u4_spec: dict[str, Any] = {
        "theory": "critical_path_scheduling",
        "entities": list(verts),
        "dependencies": u4_edges,
        "durations": durs,
        "deadline": crit_anti,
    }
    sk["units"]["u4:T2.2a"] = {
        "fixed_spec": u4_spec,
        "fixed_spec_unsat": copy.deepcopy(u4_spec),
    }
    sk["units"]["u5:T1.2b"]["synthesizer_params"] = {"target_cut_weight": 3}
    return (
        _clamp_range(slack_range, lo_cap=0, hi_cap=0),
        _clamp_range(deficit_range, lo_cap=1, hi_cap=1),
    )


_AdapterFn = Callable[
    [dict[str, Any], random.Random, tuple[int, int], tuple[int, int]],
    tuple[tuple[int, int], tuple[int, int]],
]

_ADAPTERS: dict[str, _AdapterFn] = {
    "antichain_t22b_t12.json": _adapt_antichain_t22b_t12,
    "antichain_cover_t22b_t11_t12_synth.json": _adapt_antichain_cover,
    "budget_t12_t22a.json": _adapt_budget_t12_t22a,
    "proposition_count_t31_t22b.json": _adapt_proposition_count_t31_t22b,
    "budget_t31_t22b.json": _adapt_budget_t31_t22b,
    "fan_out_t31_t11_t22b.json": _adapt_fan_out_t31_t11_t22b,
    "diamond_t22b_t11_t21_t22a.json": _adapt_diamond_t22b_t11_t21_t22a,
    "skip_t11_t21_t22a.json": _adapt_skip_t11_t21_t22a,
    "n_shape_t22b_t11_t22a_t12b.json": _adapt_n_shape_t22b_t11_t22a_t12b,
    "hourglass_t31_t11_t22b_t22a_t12b.json": _adapt_hourglass_t31_t11_t22b_t22a_t12b,
}

_TIGHT_RANGE_CLAMPS: dict[str, tuple[tuple[int, int], tuple[int, int]]] = {
    "fan_out_t22b_t11_t12b.json": ((0, 0), (1, 1)),
    "parallel_t11_t12b__t21_t22a.json": ((0, 1), (1, 1)),
    "fan_in_t11_t21_t22a.json": ((0, 1), (1, 2)),
    "linear_t11_t12b.json": ((0, 999), (1, 1)),
    "chain4_t31_t22b_t11_t12b.json": ((0, 0), (1, 1)),
    "linear_t31_t11.json": ((0, 0), (1, 1)),
    "linear_t31_t12.json": ((0, 0), (1, 1)),
    "linear_t32_t11.json": ((0, 0), (1, 1)),
    "linear_min_t12_t22a.json": ((0, 0), (1, 2)),
}


def prepare_training_skeleton(
    skeleton_path: Path,
    skeleton: dict[str, Any],
    *,
    sub_seed: int,
    slack_range: tuple[int, int],
    deficit_range: tuple[int, int],
) -> tuple[dict[str, Any], tuple[int, int], tuple[int, int]]:
    """Return a training-ready deep copy of skeleton and compatible (slack, deficit) ranges."""
    adapted = copy.deepcopy(skeleton)
    name = skeleton_path.name
    rng = random.Random(sub_seed ^ 0x5A17_A9A7)

    adapter = _ADAPTERS.get(name)
    if adapter is not None:
        eff_slack, eff_deficit = adapter(adapted, rng, slack_range, deficit_range)
        return adapted, eff_slack, eff_deficit

    clamp = _TIGHT_RANGE_CLAMPS.get(name)
    if clamp is not None:
        (s_lo_cap, s_hi_cap), (d_lo_cap, d_hi_cap) = clamp
        return (
            adapted,
            _clamp_range(slack_range, lo_cap=s_lo_cap, hi_cap=s_hi_cap),
            _clamp_range(deficit_range, lo_cap=d_lo_cap, hi_cap=d_hi_cap),
        )

    return (
        adapted,
        _clamp_range(slack_range, lo_cap=0),
        _clamp_range(deficit_range, lo_cap=1),
    )
