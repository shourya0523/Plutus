from __future__ import annotations

import json
import os
from typing import Any

import httpx

from plutus.services.research.nodes import LLMRequest, LLMResponse

_SYSTEM = (
    "You are a personal-investment research node for Plutus. "
    "Return ONLY a JSON object matching the requested schema. "
    "knowledge_cutoff in the payload is binding: do not use later information. "
    "Do not invent tickers absent from the payload. "
    "Do not include hidden chain-of-thought; put user-visible reasoning in 'rationale'."
)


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
    """Calls OpenAI or Anthropic when keys exist. CI must not set PLUTUS_LLM_LIVE."""

    def __init__(
        self,
        *,
        openai_key: str | None = None,
        anthropic_key: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.openai_key = os.environ.get("OPENAI_API_KEY") if openai_key is None else openai_key
        self.anthropic_key = os.environ.get("ANTHROPIC_API_KEY") if anthropic_key is None else anthropic_key
        self.timeout = timeout

    def complete(self, req: LLMRequest) -> LLMResponse:
        if not self.openai_key and not self.anthropic_key:
            raise NotImplementedError("live LLM skipped in CI")
        if req.provider == "anthropic" or (not self.openai_key and self.anthropic_key):
            return self._anthropic(req)
        return self._openai(req)

    def _user_content(self, req: LLMRequest) -> str:
        return json.dumps(
            {
                "prompt_version": req.prompt_version,
                "knowledge_cutoff": req.knowledge_cutoff.isoformat(),
                "payload": req.payload,
            },
            default=str,
        )

    def _openai(self, req: LLMRequest) -> LLMResponse:
        model = req.model if req.model not in {"replay-model", "frozen"} else "gpt-4o-mini"
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.openai_key}"},
                json={
                    "model": model,
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": _SYSTEM},
                        {"role": "user", "content": self._user_content(req)},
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

    def _anthropic(self, req: LLMRequest) -> LLMResponse:
        model = req.model if req.model not in {"replay-model", "frozen"} else "claude-3-5-haiku-latest"
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": self.anthropic_key or "",
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": model,
                    "max_tokens": 2048,
                    "temperature": 0,
                    "system": _SYSTEM,
                    "messages": [{"role": "user", "content": self._user_content(req)}],
                },
            )
            resp.raise_for_status()
            body = resp.json()
        text = "".join(part.get("text", "") for part in body.get("content", []) if part.get("type") == "text")
        parsed = _parse_json_object(text)
        usage = body.get("usage") or {}
        tokens = None
        if usage:
            tokens = int(usage.get("input_tokens") or 0) + int(usage.get("output_tokens") or 0)
        return LLMResponse(
            output={k: v for k, v in parsed.items() if k != "rationale"},
            rationale=str(parsed.get("rationale") or ""),
            tokens=tokens,
        )


def llm_provider_from_env(*, artifacts: dict[str, LLMResponse] | None = None, frozen_path: str | None = None):
    """Live only when explicitly opted in. Otherwise replay frozen artifacts."""
    from plutus.services.research.nodes import ReplayLLMProvider

    live = os.environ.get("PLUTUS_LLM_LIVE") == "1"
    if live and (os.environ.get("OPENAI_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")):
        return LiveLLMProvider()
    if artifacts is not None:
        return ReplayLLMProvider(artifacts)
    if frozen_path:
        return ReplayLLMProvider.from_json_path(frozen_path)
    raise NotImplementedError("live LLM skipped in CI")
