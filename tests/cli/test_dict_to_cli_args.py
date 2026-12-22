"""
Tests for __main__.py helpers: _dict_to_cli_args, prose --config, stage manifest coverage.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent

# Import helpers directly
sys.path.insert(0, str(ROOT))
from cspgen.__main__ import _dict_to_cli_args

# --- _dict_to_cli_args ---

def test_dict_to_cli_args_flags():
    result = _dict_to_cli_args({"tau": 2, "n": 9})
    assert result == ["--tau", "2", "--n", "9"]


def test_dict_to_cli_args_bool_true():
    result = _dict_to_cli_args({"tighten": True})
    assert result == ["--tighten"]


def test_dict_to_cli_args_bool_false():
    result = _dict_to_cli_args({"tighten": False})
    assert result == []


def test_dict_to_cli_args_none_skipped():
    result = _dict_to_cli_args({"tau": 2, "seed": None})
    assert "--seed" not in result
    assert "--tau" in result


def test_dict_to_cli_args_positionals_first():
    result = _dict_to_cli_args({"spec": "foo.json", "level": 3}, positional_keys={"spec"})
    assert result[0] == "foo.json"
    assert "--level" in result


def test_dict_to_cli_args_positional_list():
    result = _dict_to_cli_args({"n": [4, 5, 6]}, positional_keys={"n"})
    assert result == ["4", "5", "6"]


def test_dict_to_cli_args_flag_list():
    result = _dict_to_cli_args({"lmin": [9, 15]})
    assert result == ["--lmin", "9", "--lmin", "15"]


def test_dict_to_cli_args_underscore_to_hyphen():
    result = _dict_to_cli_args({"adapt_model": "some/model"})
    assert result == ["--adapt-model", "some/model"]


def test_dict_to_cli_args_empty():
    assert _dict_to_cli_args({}) == []


# --- prose --config dispatch (unit: config expansion, not full LLM run) ---

def test_dict_to_cli_args_prose_config_expands_to_flags():
    config = {"level": 3, "format": "training", "theme": "river", "adapt_temperature": 0.4}
    result = _dict_to_cli_args(config)
    assert "--level" in result
    assert "3" in result
    assert "--format" in result
    assert "training" in result
    assert "--adapt-temperature" in result
    assert "0.4" in result



