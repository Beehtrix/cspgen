"""Unit tests for the markdown_residue and resource_drift WARNING checks."""

from prose.prose_checks import check


def _rules(prose):
    return {r.rule_id: r for r in check(prose)}


def test_plain_prose_has_no_warning():
    rules = _rules("The ferryman waited on the shore. A skiff carried two passengers.")
    assert "markdown_residue" not in rules
    assert "resource_drift" not in rules


def test_heading_and_bold_flagged():
    rules = _rules("# The Crossing\n\nEldred the **ferryman** waited.")
    assert rules["markdown_residue"].severity == "WARNING"
    assert "heading" in rules["markdown_residue"].message
    assert "bold" in rules["markdown_residue"].message


def test_italic_flagged_but_not_bare_asterisks():
    assert "italic" in _rules("A *quiet* crossing.")["markdown_residue"].message
    assert "markdown_residue" not in _rules("The count was 5 * 3 steps.")


def test_rope_flagged_as_resource_drift():
    rules = _rules("He tied the mooring rope to a post.")
    assert rules["resource_drift"].severity == "WARNING"
    assert "rope" in rules["resource_drift"].message


def test_boat_and_vessel_not_flagged():
    assert "resource_drift" not in _rules("The vessel and the boat were moored.")


def test_drift_is_warning_not_critical():
    results = check("A cage sat on the deck.")
    drift = [r for r in results if r.rule_id == "resource_drift"]
    assert drift and all(r.severity == "WARNING" for r in drift)
