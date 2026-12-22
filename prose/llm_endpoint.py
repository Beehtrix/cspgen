"""Optional endpoint overrides for litellm calls.

Set LLM_API_BASE to route every prose LLM call (wrap, extract, adapt) to a
self-hosted OpenAI-compatible server such as llama-server (llama.cpp) or
KoboldCpp. Set LLM_API_KEY alongside it when the server requires a key.

When LLM_API_BASE is unset, the helper returns an empty dict and litellm's
own defaults apply (provider env vars such as OPENAI_API_BASE still work).
"""

import os
from collections.abc import Mapping


def endpoint_kwargs(env: Mapping[str, str] | None = None) -> dict:
    """Return litellm keyword arguments for the configured endpoint, if any."""
    source: Mapping[str, str] = os.environ if env is None else env
    kwargs: dict = {}
    base = source.get("LLM_API_BASE", "").strip()
    if base:
        kwargs["api_base"] = base
    key = source.get("LLM_API_KEY", "").strip()
    if key:
        kwargs["api_key"] = key
    return kwargs
