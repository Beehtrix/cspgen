"""
Meta-test: every rule ID (Rx / Px) that appears in docs/guides/ or
tests/adversarial/ must be accompanied by its canonical bracketed slug.

Canonical registry is parsed from docs/guides/code_audit_criteria.md, which
uses the format:  **R4 [`internal-invariants`]**

Compact back-reference lines (containing "see §") are intentionally exempted -
those lines name the section where slugs are expanded and carry no slug themselves.

The criteria file itself is excluded from scanning.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

# Anchor to repo root regardless of pytest execution directory
_REPO_ROOT = Path(__file__).resolve().parents[2]
_CRITERIA = _REPO_ROOT / "docs" / "guides" / "code_audit_criteria.md"
_DOCS_DIR = _REPO_ROOT / "docs" / "guides"
_ADV_DIR = _REPO_ROOT / "tests" / "adversarial"

# Matches: **R4 [`internal-invariants`]** or **R4 [internal-invariants]**
_RULE_DEF = re.compile(r"\*\*([RP]\d+)\s+\[`?([a-z0-9-]+)`?\]")

# Matches bare R4 or P6, but ignores dotted sub-clauses like P8.1 or P8.3
_BARE_RULE = re.compile(r"\b([RP]\d+)(?!\.\d)\b")


def _load_registry() -> dict[str, str]:
    if not _CRITERIA.exists():
        pytest.fail(f"Audit criteria file not found at {_CRITERIA}")
    rules = dict(_RULE_DEF.findall(_CRITERIA.read_text(encoding="utf-8")))
    assert len(rules) >= 19, (
        f"Registry parser found only {len(rules)} rules; expected at least 19"
    )
    return rules


_REGISTRY = _load_registry()


def _target_files() -> list[Path]:
    md = [f for f in _DOCS_DIR.glob("*.md") if f.resolve() != _CRITERIA.resolve()]
    py = list(_ADV_DIR.glob("*.py"))
    files = md + py
    assert len(files) >= 5, f"Sanity check failed: only found {len(files)} target files to lint"
    return files


@pytest.mark.parametrize("fpath", _target_files(), ids=lambda p: p.name)
def test_no_bare_rule_ids(fpath: Path) -> None:
    lines = fpath.read_text(encoding="utf-8").splitlines()
    failures: list[str] = []

    for lineno, line in enumerate(lines, 1):
        # Exempt intentional compact index lines that point to full sections
        if "see §" in line or "transient review shorthand" in line:
            continue

        for m in _BARE_RULE.finditer(line):
            rule_id = m.group(1)
            if rule_id not in _REGISTRY:
                continue
            slug = _REGISTRY[rule_id]

            # Tolerates both [slug] and [`slug`]
            if f"[{slug}]" not in line and f"[`{slug}`]" not in line:
                failures.append(
                    f"  line {lineno}: {rule_id!r} missing [{slug}]\n"
                    f"    {line.strip()}"
                )

    if failures:
        pytest.fail(
            f"{fpath.relative_to(_REPO_ROOT)}: {len(failures)} bare/drifted rule ID(s):\n"
            + "\n".join(failures)
        )
