"""
Quality grading for pair_exclusion puzzles.

Called by both build_annotated_catalog.py (catalog entries) and
backward_synthesizer.py (synthesized output).  Entry dict contract:

  Required: regime, solvable_at_tau, tau, n, capacity, L_min, N_paths, witness
  witness: list of {"dir": "L->R"|"R->L", "cargo": [...]} dicts (step key optional)

For synthesizer output, use grade_certified_spec() which adapts the certified
spec format (capacity / objects) to the entry format expected here.
"""

import math


def _require_non_bool_int(entry: dict, field: str, min_val: int) -> int:
    val = entry[field]
    if isinstance(val, bool) or not isinstance(val, int) or val < min_val:
        raise ValueError(f"evaluate_puzzle_grade: {field} must be an integer >= {min_val}, got {val!r}")
    return val


def _validate_entry(entry: dict) -> None:
    """Validate catalog entry fields and witness structure (R7). Raises KeyError/ValueError/TypeError."""
    if not isinstance(entry, dict):
        raise ValueError(f"evaluate_puzzle_grade: entry must be a dict, got {type(entry).__name__}")
    required = {"regime", "solvable_at_tau", "tau", "n", "L_min", "N_paths", "capacity", "witness"}
    missing = required - entry.keys()
    if missing:
        raise KeyError(f"evaluate_puzzle_grade: missing required keys {sorted(missing)}")
    _require_non_bool_int(entry, "capacity", 1)
    _require_non_bool_int(entry, "n", 0)
    _require_non_bool_int(entry, "tau", 0)
    if entry["L_min"] is not None:
        _require_non_bool_int(entry, "L_min", 0)
    if not isinstance(entry["solvable_at_tau"], bool):
        raise ValueError(
            f"evaluate_puzzle_grade: solvable_at_tau must be a bool, got {entry['solvable_at_tau']!r}"
        )
    # N_paths and witness are only defined for solvable entries; unsolvable
    # entries carry None and are rejected by evaluate_puzzle_grade.
    if not entry["solvable_at_tau"]:
        return

    _require_non_bool_int(entry, "L_min", 1)
    _require_non_bool_int(entry, "N_paths", 1)

    witness = entry["witness"]
    if not isinstance(witness, list):
        raise TypeError(f"evaluate_puzzle_grade: 'witness' must be a list, got {type(witness).__name__}")

    for i, step in enumerate(witness):
        if not isinstance(step, dict):
            raise TypeError(f"evaluate_puzzle_grade: witness[{i}] must be a dict, got {type(step).__name__}")
        if "dir" not in step or "cargo" not in step:
            raise KeyError(f"evaluate_puzzle_grade: witness[{i}] missing 'dir' or 'cargo' key")
        if not isinstance(step["cargo"], (list, tuple)):
            raise TypeError(f"evaluate_puzzle_grade: witness[{i}]['cargo'] must be a list or tuple")


def _count_witness_backtracking(witness: object) -> int:
    """Count non-empty R->L return crossings when a valid witness list is present."""
    if not isinstance(witness, list):
        return 0
    return sum(
        1 for step in witness
        if isinstance(step, dict) and step.get("dir") == "R->L" and len(step.get("cargo", ())) > 0
    )


def _reject_grade(entry: dict, reason: str) -> dict:
    """Build a REJECT grade preserving witness backtracking/uniqueness when present."""
    n_paths = entry.get("N_paths")
    unique_solution = (
        not isinstance(n_paths, bool) and isinstance(n_paths, int) and n_paths == 1
    )
    return {
        "tier": "REJECT",
        "score": 0,
        "n_backtracking_steps": _count_witness_backtracking(entry.get("witness")),
        "unique_solution": unique_solution,
        "rejection_reasons": [reason],
    }


def evaluate_puzzle_grade(entry: dict) -> dict:
    """Compute puzzle quality tier and metrics for downstream filtering.

    Returns a dict with keys: tier, score, n_backtracking_steps,
    unique_solution, rejection_reasons.

    Tier S / A / B are playable grades. REJECT covers split, unsolvable,
    tau<2 (unless WGC-family relay), zero backtracking steps, N_paths>64,
    or L_min below the capacity-relative floor.

    L_min floor: 2ceil(n/cap)-1 -- the minimum crossing count for n items at
    capacity cap with no deadlock.  Applying an absolute floor (e.g. >=9)
    incorrectly discards tau=3/4 puzzles where large-boat physics make L_min=5
    or L_min=7 the physically correct depth.

    N_paths limit: 64.  At capacity >= 3, puzzles with dozens of optimal paths
    can still be challenging; the tau=2 extremal cutoff of 16 was too tight for
    larger-boat regimes.

    tau<2 exception: tau=1 graphs where L_min == 2*n+1 and n_backtracking >= 1
    pass the tau gate as the WGC-family relay pattern.
    """
    _validate_entry(entry)

    if entry["regime"] != "shuttle":
        return _reject_grade(entry, "not_shuttle_regime")
    if not entry["solvable_at_tau"]:
        return _reject_grade(entry, "unsolvable_at_tau")

    tau = entry["tau"]
    n_cargo = entry["n"]
    lmin = entry["L_min"]
    n_paths = entry["N_paths"]
    n_backtracking = _count_witness_backtracking(entry["witness"])

    reasons = []
    if tau < 2:
        is_wgc_family = (tau == 1 and lmin == 2 * n_cargo + 1 and n_backtracking >= 1)
        if not is_wgc_family:
            reasons.append("tau_less_than_2")
    if n_backtracking == 0:
        reasons.append("all_returns_empty")
    if n_paths > 64:
        reasons.append("n_paths_exceeds_64")

    cap = entry["capacity"]
    capacity_floor = 2 * math.ceil(n_cargo / cap) - 1
    if lmin < capacity_floor:
        reasons.append("lmin_below_capacity_floor")

    if reasons:
        return {
            "tier": "REJECT",
            "score": 0,
            "n_backtracking_steps": n_backtracking,
            "unique_solution": n_paths == 1,
            "rejection_reasons": reasons,
        }

    score = 60
    if n_paths <= 2:
        score += 25
    elif n_paths <= 6:
        score += 15
    elif n_paths <= 12:
        score += 5

    score += min(15, n_backtracking * 5)

    if score >= 90 and n_paths <= 2 and n_backtracking >= 2:
        tier = "S"
    elif score >= 75:
        tier = "A"
    else:
        tier = "B"

    return {
        "tier": tier,
        "score": score,
        "n_backtracking_steps": n_backtracking,
        "unique_solution": n_paths == 1,
        "rejection_reasons": [],
    }


def grade_certified_spec(spec: dict) -> dict:
    """Grade a certified spec as produced by backward_synthesizer._certify().

    Adapts the spec format (capacity, objects) to the entry format expected
    by evaluate_puzzle_grade.  Synthesized specs are always shuttle-regime
    SAT puzzles -- the synthesizer only returns specs that cleared all gates.
    """
    if not isinstance(spec, dict):
        raise ValueError(f"grade_certified_spec: spec must be a dict, got {type(spec).__name__}")
    required = {"objects", "tau", "capacity", "L_min", "N_paths"}
    missing = required - spec.keys()
    if missing:
        raise KeyError(f"grade_certified_spec: missing required keys {sorted(missing)}")
    if not isinstance(spec["objects"], (list, tuple)) or not spec["objects"]:
        raise ValueError("grade_certified_spec: 'objects' must be a non-empty list or tuple")

    n_cargo = len(spec["objects"]) - 1  # non-escort count
    regime = spec.get("regime", "shuttle")
    raw_solvable = spec.get("solvable_at_tau")
    solvable_at_tau = raw_solvable if isinstance(raw_solvable, bool) else True
    entry = {
        "regime": regime,
        "solvable_at_tau": solvable_at_tau,
        "tau": spec["tau"],
        "n": n_cargo,
        "capacity": spec["capacity"],
        "L_min": spec["L_min"],
        "N_paths": spec["N_paths"],
        "witness": spec.get("witness") or [],
    }
    return evaluate_puzzle_grade(entry)
