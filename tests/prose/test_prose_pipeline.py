"""
Round-trip tests for Template-First Cascade prose pipeline.
Requires PROSE_MODEL env var set to a litellm model string, e.g.:
  PROSE_MODEL=openrouter/google/gemini-2.5-flash  (with OPENROUTER_API_KEY)
  PROSE_MODEL=ollama/llama3                        (with Ollama running locally)
"""
import json
import os

import pytest

pytestmark = pytest.mark.llm

SPEC_WGC = os.path.join(
    os.path.dirname(__file__), "..", "..", "specs", "pair_exclusion", "wolf_goat_cabbage.json"
)

pytest.importorskip("litellm", reason="litellm not installed")

_MODEL = os.environ.get("PROSE_MODEL")
if not _MODEL:
    pytest.skip("Set PROSE_MODEL to run prose pipeline tests", allow_module_level=True)


@pytest.fixture(scope="module")
def wgc_spec():
    with open(SPEC_WGC) as f:
        return json.load(f)


def test_round_trip_l0(wgc_spec):
    from prose.certify_prose import load_theme_data, run_cascade
    assert _MODEL is not None
    theme_data = load_theme_data("pair_exclusion", "river", wgc_spec)
    result = run_cascade(wgc_spec, target_level=0, theory_name="pair_exclusion", theme_data=theme_data, extract_model=_MODEL)
    assert result.certified, f"L0 cascade failed: {result.cascade_log}"


def test_round_trip_l3(wgc_spec):
    from prose.certify_prose import load_theme_data, run_cascade
    assert _MODEL is not None
    theme_data = load_theme_data("pair_exclusion", "river", wgc_spec)
    result = run_cascade(wgc_spec, target_level=3, theory_name="pair_exclusion", theme_data=theme_data, extract_model=_MODEL, adapt_model=_MODEL)
    assert result.certified, f"L3 cascade failed: {result.cascade_log}"
