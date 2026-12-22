"""Unit tests for the LLM_API_BASE / LLM_API_KEY endpoint override."""

from prose.llm_endpoint import endpoint_kwargs


def test_unset_returns_empty(monkeypatch):
    monkeypatch.delenv("LLM_API_BASE", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert endpoint_kwargs() == {}


def test_base_only(monkeypatch):
    monkeypatch.setenv("LLM_API_BASE", "http://127.0.0.1:8080/v1")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert endpoint_kwargs() == {"api_base": "http://127.0.0.1:8080/v1"}


def test_base_and_key(monkeypatch):
    monkeypatch.setenv("LLM_API_BASE", " http://127.0.0.1:8080/v1 ")
    monkeypatch.setenv("LLM_API_KEY", "sk-local")
    assert endpoint_kwargs() == {"api_base": "http://127.0.0.1:8080/v1", "api_key": "sk-local"}


def test_blank_values_ignored(monkeypatch):
    monkeypatch.setenv("LLM_API_BASE", "   ")
    monkeypatch.setenv("LLM_API_KEY", "")
    assert endpoint_kwargs() == {}
