"""Minimal OpenAI-compatible chat client.

Deliberately small: one non-streaming call and one streaming call. Swap it for the
provider SDK of your choice without touching the router, which only needs
``complete`` / ``stream`` and a usage tuple.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from stacksprout.config import LLMModelConfig


class LLMError(RuntimeError):
    """Upstream rejected the call (bad key, unknown model, quota, ...)."""


def _endpoint(cfg: LLMModelConfig) -> str:
    base = (cfg.base_url or "").rstrip("/")
    if not base:
        raise LLMError("STACKSPROUT_LLM_BASE_URL is not configured.")
    return base if base.endswith("/chat/completions") else f"{base}/chat/completions"


def _headers(cfg: LLMModelConfig) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if key := cfg.resolved_api_key():
        headers["Authorization"] = f"Bearer {key}"
    return headers


def _payload(cfg: LLMModelConfig, messages: list[dict[str, Any]], *, stream: bool) -> dict[str, Any]:
    return {
        "model": cfg.default_model or cfg.model,
        "messages": messages,
        "stream": stream,
        # Ask for usage on the final chunk where the provider supports it.
        "stream_options": {"include_usage": True} if stream else None,
    }


def _usage(body: dict[str, Any]) -> tuple[int, int]:
    usage = body.get("usage") or {}
    return int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)


async def complete(cfg: LLMModelConfig, messages: list[dict[str, Any]]) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=cfg.timeout_seconds) as client:
        res = await client.post(
            _endpoint(cfg), headers=_headers(cfg), json=_payload(cfg, messages, stream=False)
        )
        if res.status_code >= 400:
            raise LLMError(f"Upstream returned HTTP {res.status_code}: {res.text[:300]}")
        body = res.json()

    choice = (body.get("choices") or [{}])[0].get("message") or {}
    prompt_tokens, output_tokens = _usage(body)
    return {
        "content": choice.get("content") or "",
        "model": body.get("model") or cfg.model,
        "prompt_tokens": prompt_tokens,
        "output_tokens": output_tokens,
        "estimated": not bool(body.get("usage")),
    }


async def stream(cfg: LLMModelConfig, messages: list[dict[str, Any]]) -> AsyncIterator[dict[str, Any]]:
    """Yield ``{"delta": str}`` chunks and a final ``{"usage": {...}}`` frame."""
    async with httpx.AsyncClient(timeout=cfg.timeout_seconds) as client, client.stream(
        "POST", _endpoint(cfg), headers=_headers(cfg), json=_payload(cfg, messages, stream=True)
    ) as res:
        if res.status_code >= 400:
            detail = (await res.aread()).decode("utf-8", "ignore")
            raise LLMError(f"Upstream returned HTTP {res.status_code}: {detail[:300]}")
        async for line in res.aiter_lines():
            if not line or not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                frame = json.loads(data)
            except json.JSONDecodeError:
                continue
            if usage := frame.get("usage"):
                yield {
                    "usage": {
                        "prompt_tokens": int(usage.get("prompt_tokens") or 0),
                        "output_tokens": int(usage.get("completion_tokens") or 0),
                        "estimated": False,
                    }
                }
                continue
            choice = (frame.get("choices") or [{}])[0].get("delta") or {}
            if text := choice.get("content"):
                yield {"delta": text}
