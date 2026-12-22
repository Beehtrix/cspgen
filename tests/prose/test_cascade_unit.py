import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from unittest.mock import MagicMock, patch

import pytest

from prose.certify_prose import (
    CascadeResult,
    PhaseRecord,
    UnsupportedLevelError,
    _check_supported_config,
    _run_pre_extract_invariants,
    _sha256_prefix,
    run_cascade,
)
from prose.prose_to_spec import TokenBudgetExhaustedError, extract

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_mock_resp(finish_reason: str, content: str = '{"theory":"pair_exclusion"}') -> MagicMock:
    choice = MagicMock()
    choice.finish_reason = finish_reason
    choice.message.content = content
    resp = MagicMock()
    resp.choices = [choice]
    return resp


_SPEC = {
    "theory": "pair_exclusion",
    "objects": ["fox", "goat", "cabbage"],
    "escort": "farmer",
    "predation": [["fox", "goat"], ["goat", "cabbage"]],
    "capacity": 1,
}


# ---------------------------------------------------------------------------
# Group 1: TokenBudgetExhaustedError in extract()
# ---------------------------------------------------------------------------

def test_token_budget_exhausted_on_length_finish_reason():
    mock_theory = MagicMock()
    mock_theory.extractor_schema.return_value = {}
    mock_theory.required_fields.return_value = []

    with patch("prose.prose_to_spec.load_theory", return_value=mock_theory), \
         patch("prose.prose_to_spec._load_prompt_template", return_value="extract {prose}"), \
         patch("prose.prose_to_spec.litellm.completion", return_value=_make_mock_resp("length")):
        with pytest.raises(TokenBudgetExhaustedError):
            extract("some prose", "mock-model", theory_name="pair_exclusion")


def test_token_budget_exhausted_on_max_tokens_finish_reason():
    mock_theory = MagicMock()
    mock_theory.extractor_schema.return_value = {}
    mock_theory.required_fields.return_value = []

    with patch("prose.prose_to_spec.load_theory", return_value=mock_theory), \
         patch("prose.prose_to_spec._load_prompt_template", return_value="extract {prose}"), \
         patch("prose.prose_to_spec.litellm.completion", return_value=_make_mock_resp("max_tokens")):
        with pytest.raises(TokenBudgetExhaustedError):
            extract("some prose", "mock-model", theory_name="pair_exclusion")


def test_token_budget_not_raised_on_stop_finish_reason():
    mock_theory = MagicMock()
    mock_theory.extractor_schema.return_value = {}
    mock_theory.required_fields.return_value = []

    with patch("prose.prose_to_spec.load_theory", return_value=mock_theory), \
         patch("prose.prose_to_spec._load_prompt_template", return_value="extract {prose}"), \
         patch("prose.prose_to_spec.litellm.completion", return_value=_make_mock_resp("stop")):
        result = extract("some prose", "mock-model", theory_name="pair_exclusion")
    assert isinstance(result, dict)


# ---------------------------------------------------------------------------
# Group 2: _check_supported_config
# ---------------------------------------------------------------------------

def test_unsupported_level_raises_for_unknown_theory_level():
    with pytest.raises(UnsupportedLevelError):
        _check_supported_config("pair_exclusion", 4, "cascade")


def test_unsupported_wrap_mode_raises():
    with pytest.raises(UnsupportedLevelError):
        _check_supported_config("step_precedence", 0, "adapt")


def test_valid_config_does_not_raise():
    _check_supported_config("pair_exclusion", 3, "cascade")
    _check_supported_config("critical_path_scheduling", 2, "template")


# ---------------------------------------------------------------------------
# Group 3: _sha256_prefix
# ---------------------------------------------------------------------------

def test_sha256_prefix_length():
    result = _sha256_prefix("hello world")
    assert len(result) == 16


def test_sha256_prefix_deterministic():
    text = "deterministic input"
    assert _sha256_prefix(text) == _sha256_prefix(text)


# ---------------------------------------------------------------------------
# Group 4: _run_pre_extract_invariants
# ---------------------------------------------------------------------------

def test_invariants_pass_with_all_entities_present():
    adapted_text = (
        "The farmer took the fox, goat, and cabbage. "
        "The boat holds at most 1 passenger."
    )
    _run_pre_extract_invariants(adapted_text, _SPEC, {})


def test_invariants_fail_when_object_missing():
    adapted_text = (
        "The farmer took the fox and goat. "
        "The boat holds at most 1 passenger."
    )
    with pytest.raises(AssertionError):
        _run_pre_extract_invariants(adapted_text, _SPEC, {})


def test_invariants_pass_capacity_as_word():
    spec = {
        "theory": "pair_exclusion",
        "objects": ["fox", "goat"],
        "escort": "farmer",
        "predation": [],
        "capacity": 2,
    }
    adapted_text = "The farmer took the fox and goat. The boat holds at most two passengers."
    _run_pre_extract_invariants(adapted_text, spec, {})


def test_invariants_fail_capacity_missing():
    spec = {
        "theory": "pair_exclusion",
        "objects": ["fox", "goat"],
        "escort": "farmer",
        "predation": [],
        "capacity": 2,
    }
    adapted_text = "The farmer took the fox and goat. The boat is small."
    with pytest.raises(AssertionError):
        _run_pre_extract_invariants(adapted_text, spec, {})


def test_invariants_with_name_map():
    spec = {
        "theory": "pair_exclusion",
        "objects": ["fox", "goat", "cabbage"],
        "escort": "farmer",
        "predation": [["fox", "goat"]],
        "capacity": 1,
    }
    theme_data = {"name_map": {"fox": "Rufus", "goat": "Bella", "cabbage": "Greens", "farmer": "Henri"}}
    adapted_text = "Henri took Rufus, Bella, and Greens. The boat holds at most 1 passenger."
    _run_pre_extract_invariants(adapted_text, spec, theme_data)


# ---------------------------------------------------------------------------
# Group 5: CascadeResult.to_certificate
# ---------------------------------------------------------------------------

def test_cascade_result_to_certificate_fields():
    phase_record = PhaseRecord(
        phase="template-L2",
        phase_attempt=1,
        gate_passed=True,
        gate_reason=None,
        draft_sha256="abc1234567890123",
    )
    cascade_result = CascadeResult(
        certified=True,
        winning_mode="template",
        output_level=2,
        target_level=2,
        target_level_met=True,
        degraded=False,
        attempt_count=1,
        total_cascade_attempts=1,
        prose_params={"distribution_level": 2, "lexical_mask": "masked", "thematic_naming": True, "embedding": "naturalised"},
        prose="The farmer and animals crossed the river.",
        extracted_spec={"theory": "pair_exclusion"},
        cascade_log=[phase_record],
        spec=_SPEC,
    )

    cert = cascade_result.to_certificate(spec_path="/some/spec.json")

    expected_keys = {
        "certified",
        "winning_mode",
        "output_level",
        "target_level",
        "target_level_met",
        "degraded",
        "attempt_count",
        "phase_count",
        "total_cascade_attempts",
        "prose_params",
        "prose",
        "extracted_spec",
        "cascade_log",
        "generated_at",
        "schema_version",
    }
    assert expected_keys.issubset(cert.keys())


# ---------------------------------------------------------------------------
# Group 6: run_cascade with mocked dependencies
# ---------------------------------------------------------------------------

def test_run_cascade_l2_template_passes_first_try():
    with patch("prose.certify_prose.render_deterministic", return_value="rendered prose"), \
         patch("prose.certify_prose.run_template_phase", return_value=(True, None)):
        result = run_cascade(
            spec=_SPEC,
            target_level=2,
            theory_name="pair_exclusion",
            theme_data={},
            extract_model="mock-extract",
            adapt_model="mock-adapt",
        )

    assert result.output_level == 2
    assert result.degraded is False


def test_run_cascade_degrades_to_l0_when_all_higher_fail():
    with patch("prose.certify_prose.render_deterministic", return_value="rendered prose"), \
         patch("prose.certify_prose.run_template_phase", return_value=(False, None)):
        result = run_cascade(
            spec=_SPEC,
            target_level=2,
            theory_name="pair_exclusion",
            theme_data={},
            extract_model="mock-extract",
            adapt_model="mock-adapt",
        )

    assert result.output_level == 0
    assert result.degraded is True


def test_run_cascade_floor_fail_certified_false():
    """When all phases fail including the L0 floor, certified must be False."""
    with patch("prose.certify_prose.render_deterministic", return_value="rendered prose"), \
         patch("prose.certify_prose.run_template_phase", return_value=(False, None)):
        result = run_cascade(
            spec=_SPEC,
            target_level=2,
            theory_name="pair_exclusion",
            theme_data={},
            extract_model="mock-extract",
            adapt_model="mock-adapt",
        )

    assert result.certified is False
    assert result.output_level == 0
    assert result.degraded is True


def test_run_cascade_target_zero_floor_fail_is_degraded():
    """Target level 0 with a failing floor: not certified, so degraded must be True."""
    with patch("prose.certify_prose.render_deterministic", return_value="rendered prose"), \
         patch("prose.certify_prose.run_template_phase", return_value=(False, None)):
        result = run_cascade(
            spec=_SPEC,
            target_level=0,
            theory_name="pair_exclusion",
            theme_data={},
            extract_model="mock-extract",
            adapt_model="mock-adapt",
        )

    assert result.certified is False
    assert result.degraded is True


def test_run_cascade_certificate_records_extract_model_and_extracted_spec():
    """Certificates must carry the extract model and the spec the gate checked."""
    mock_extracted = {"theory": "pair_exclusion", "marker": "gate-checked"}
    with patch("prose.certify_prose.render_deterministic", return_value="rendered prose"), \
         patch("prose.certify_prose.run_template_phase", return_value=(True, mock_extracted)):
        result = run_cascade(
            spec=_SPEC,
            target_level=2,
            theory_name="pair_exclusion",
            theme_data={},
            extract_model="mock-extract",
            adapt_model="mock-adapt",
        )

    cert = result.to_certificate()
    assert cert["extract_model"] == "mock-extract"
    assert cert["extracted_spec"] == mock_extracted


def test_pre_extract_invariant_raises_assertion_error_on_dropped_escort():
    """The invariant must raise AssertionError (the caller escalates on that type), not rely on assert."""
    from prose.certify_prose import _run_pre_extract_invariants
    spec = {"escort": "Farmer", "objects": ["Wolf"], "predation": [], "capacity": 1}
    try:
        _run_pre_extract_invariants("The wolf sits alone. Holds at most 1.", spec, {})
    except AssertionError as e:
        assert "Escort dropped" in str(e)
    else:
        raise AssertionError("expected AssertionError for dropped escort")


def test_certificate_total_counts_llm_calls_not_phases():
    """total_cascade_attempts is LLM calls (plan rev 10); phase_count is the phase records."""
    from prose.certify_prose import CascadeResult, PhaseRecord
    log = [
        PhaseRecord(phase="adapt-L3", phase_attempt=1, gate_passed=False,
                    gate_reason="prose_check: x", draft_sha256="a", llm_call_count=0),
        PhaseRecord(phase="adapt-L3", phase_attempt=1, gate_passed=False,
                    gate_reason="gate", draft_sha256="b", llm_call_count=2),
        PhaseRecord(phase="template-L2", phase_attempt=1, gate_passed=True,
                    gate_reason=None, draft_sha256="c", llm_call_count=1),
    ]
    result = CascadeResult(
        certified=True, winning_mode="template", output_level=2, target_level=3,
        target_level_met=False, degraded=True, attempt_count=len(log),
        phase_count=len(log), total_cascade_attempts=sum(p.llm_call_count for p in log),
        prose_params={}, prose="p", extracted_spec=None, cascade_log=log, spec=_SPEC,
    )
    cert = result.to_certificate()
    assert cert["phase_count"] == 3
    assert cert["total_cascade_attempts"] == 3
