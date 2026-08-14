from __future__ import annotations

import json
import os
from typing import Any

import httpx

from plutus.services.research.nodes import LLMRequest, LLMResponse

OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_OPENROUTER_MODEL = "anthropic/claude-sonnet-4"
OPENROUTER_APP_URL = "https://github.com/shourya0523/Plutus"
OPENROUTER_APP_TITLE = "Plutus"
_REPLAY_MODELS = {"replay-model", "frozen"}

_SYSTEM = (
    "You are a personal-investment research node for Plutus. "
    "Return ONLY a JSON object matching the requested schema. "
    "knowledge_cutoff in the payload is binding: do not use later information. "
    "Do not invent tickers absent from the payload. "
    "Do not include hidden chain-of-thought; put user-visible reasoning in 'rationale'."
)


def resolve_openrouter_model(model: str | None) -> str:
    if not model or model in _REPLAY_MODELS:
        return os.environ.get("OPENROUTER_MODEL") or DEFAULT_OPENROUTER_MODEL
    return model


def openrouter_headers(api_key: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": os.environ.get("OPENROUTER_HTTP_REFERER") or OPENROUTER_APP_URL,
        "X-Title": os.environ.get("OPENROUTER_APP_TITLE") or OPENROUTER_APP_TITLE,
    }


def _parse_json_object(text: str) -> dict[str, Any]:
    blob = text.strip()
    if blob.startswith("```"):
        parts = blob.split("```", 2)
        blob = parts[1] if len(parts) > 1 else blob
        if blob.startswith("json"):
            blob = blob[4:]
        blob = blob.strip()
    return json.loads(blob)


class LiveLLMProvider:
    """OpenRouter chat completions. CI must not set PLUTUS_LLM_LIVE."""

    def __init__(self, *, api_key: str | None = None, timeout: float = 60.0) -> None:
        self.api_key = os.environ.get("OPENROUTER_API_KEY") if api_key is None else api_key
        self.timeout = timeout

    def complete(self, req: LLMRequest) -> LLMResponse:
        if not self.api_key:
            raise NotImplementedError("live LLM skipped in CI")
        model = resolve_openrouter_model(req.model)
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(
                OPENROUTER_CHAT_URL,
                headers=openrouter_headers(self.api_key),
                json={
                    "model": model,
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": _SYSTEM},
                        {"role": "user", "content": _user_content(req)},
                    ],
                },
            )
            resp.raise_for_status()
            body = resp.json()
        content = body["choices"][0]["message"]["content"]
        parsed = _parse_json_object(content)
        usage = body.get("usage") or {}
        return LLMResponse(
            output={k: v for k, v in parsed.items() if k != "rationale"},
            rationale=str(parsed.get("rationale") or ""),
            tokens=usage.get("total_tokens"),
        )


def _user_content(req: LLMRequest) -> str:
    return json.dumps(
        {
            "prompt_version": req.prompt_version,
            "knowledge_cutoff": req.knowledge_cutoff.isoformat(),
            "payload": req.payload,
        },
        default=str,
    )


def llm_provider_from_env(*, artifacts: dict[str, LLMResponse] | None = None, frozen_path: str | None = None):
    """Live only when explicitly opted in with OPENROUTER_API_KEY. Otherwise replay."""
    from plutus.services.research.nodes import ReplayLLMProvider

    live = os.environ.get("PLUTUS_LLM_LIVE") == "1"
    if live and os.environ.get("OPENROUTER_API_KEY"):
        return LiveLLMProvider()
    if artifacts is not None:
        return ReplayLLMProvider(artifacts)
    if frozen_path:
        return ReplayLLMProvider.from_json_path(frozen_path)
    raise NotImplementedError("live LLM skipped in CI")
