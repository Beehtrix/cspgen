"""
Unit tests for TheoryBase.equivalence_check (pair_exclusion).
No LLM or API key required.
"""
from theories.pair_exclusion.solver import PairExclusionTheory

theory = PairExclusionTheory()

WGC = {
    "theory": "pair_exclusion",
    "objects": ["Farmer", "Wolf", "Goat", "Cabbage"],
    "escort": "Farmer",
    "start": {"Farmer": "L", "Wolf": "L", "Goat": "L", "Cabbage": "L"},
    "goal":  {"Farmer": "R", "Wolf": "R", "Goat": "R", "Cabbage": "R"},
    "predation": [["Wolf", "Goat"], ["Goat", "Cabbage"]],
    "capacity": 1,
}


def _renamed(spec, mapping):
    """Return a copy of spec with all object names replaced via mapping."""
    import copy
    s = copy.deepcopy(spec)
    s['objects'] = [mapping.get(o, o) for o in s['objects']]
    s['escort'] = mapping.get(s['escort'], s['escort'])
    s['start'] = {mapping.get(k, k): v for k, v in s['start'].items()}
    s['goal']  = {mapping.get(k, k): v for k, v in s['goal'].items()}
    s['predation'] = [[mapping.get(a, a), mapping.get(b, b)] for a, b in s['predation']]
    return s


def test_identical_spec():
    import copy
    assert theory.equivalence_check(WGC, copy.deepcopy(WGC)) is True


def test_isomorphic_renamed_objects():
    # Rename non-escort objects -- graph topology unchanged
    mapping = {"Wolf": "Fox", "Goat": "Hen", "Cabbage": "Grain"}
    extr = _renamed(WGC, mapping)
    assert theory.equivalence_check(WGC, extr) is True


def test_full_rename_including_escort():
    # Even the escort renamed -- still same puzzle structure
    mapping = {"Farmer": "Pilot", "Wolf": "Fox", "Goat": "Hen", "Cabbage": "Grain"}
    extr = _renamed(WGC, mapping)
    assert theory.equivalence_check(WGC, extr) is True


def test_dropped_predation_edge():
    import copy
    extr = copy.deepcopy(WGC)
    extr['predation'] = [["Wolf", "Goat"]]  # Goat-Cabbage dropped
    assert theory.equivalence_check(WGC, extr) is False


def test_added_predation_edge():
    import copy
    extr = copy.deepcopy(WGC)
    extr['predation'] = [["Wolf", "Goat"], ["Goat", "Cabbage"], ["Wolf", "Cabbage"]]
    assert theory.equivalence_check(WGC, extr) is False


def test_wrong_capacity():
    import copy
    extr = copy.deepcopy(WGC)
    extr['capacity'] = 2
    assert theory.equivalence_check(WGC, extr) is False


def test_escort_swapped_with_non_escort():
    # Escort identity changed -- different puzzle
    import copy
    extr = copy.deepcopy(WGC)
    extr['escort'] = "Wolf"
    assert theory.equivalence_check(WGC, extr) is False


def test_start_goal_swapped():
    import copy
    extr = copy.deepcopy(WGC)
    extr['start'], extr['goal'] = copy.deepcopy(WGC['goal']), copy.deepcopy(WGC['start'])
    assert theory.equivalence_check(WGC, extr) is False


def test_missing_required_field():
    import copy
    extr = copy.deepcopy(WGC)
    del extr['capacity']
    assert theory.equivalence_check(WGC, extr) is False


def test_missing_required_field_in_orig():
    import copy
    orig = copy.deepcopy(WGC)
    del orig['capacity']
    assert theory.equivalence_check(orig, WGC) is False


def test_malformed_start_in_orig():
    import copy
    orig = copy.deepcopy(WGC)
    orig['start'] = {"Farmer": "L", "Wolf": "L"}  # Goat and Cabbage absent
    assert theory.equivalence_check(orig, WGC) is False


def test_empty_predation_graph():
    # No predation edges -- trivially isomorphic; only capacity and roles matter
    import copy
    orig = copy.deepcopy(WGC)
    orig['predation'] = []
    extr = copy.deepcopy(orig)
    extr['objects'] = ["Pilot", "A", "B", "C"]
    extr['escort'] = "Pilot"
    extr['start'] = {"Pilot": "L", "A": "L", "B": "L", "C": "L"}
    extr['goal']  = {"Pilot": "R", "A": "R", "B": "R", "C": "R"}
    extr['predation'] = []
    assert theory.equivalence_check(orig, extr) is True


def test_empty_predation_wrong_capacity():
    import copy
    orig = copy.deepcopy(WGC)
    orig['predation'] = []
    extr = copy.deepcopy(orig)
    extr['capacity'] = 2
    assert theory.equivalence_check(orig, extr) is False


def test_non_bipartite_and_malformed_specs_return_false():
    import copy
    non_bip = copy.deepcopy(WGC)
    non_bip['predation'] = [["Wolf", "Goat"], ["Goat", "Cabbage"], ["Wolf", "Cabbage"]]
    assert theory.equivalence_check(WGC, non_bip) is False
    assert theory.equivalence_check(non_bip, non_bip) is False
    assert theory.equivalence_check("not-a-dict", WGC) is False  # type: ignore[arg-type]
    assert theory.equivalence_check(WGC, {**WGC, "capacity": True}) is False
    assert theory.equivalence_check(WGC, {**WGC, "objects": [["Farmer"], "Wolf"]}) is False
    assert theory.equivalence_check(
        WGC, {**WGC, "start": {**WGC["start"], "Wolf": ["L"]}}
    ) is False
