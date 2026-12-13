"""Minimal OpenAI-compatible chat client.

One non-streaming call, one streaming call and a model listing. The router depends on
this surface only, so swapping in a vendor SDK means reimplementing three functions.

Two things are deliberate:

* the upstream URL is validated before every call — a workspace administrator cannot
  point the deployment at an internal address through ``STACKSPROUT_LLM_BASE_URL``;
* upstream error bodies are truncated and never returned verbatim to a browser, because
  they can echo the key or the prompt back.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import urlparse

import httpx

from stacksprout.config import LLMModelConfig
from stacksprout.engine.web_fetch import public_addresses, public_url
from stacksprout.features.ai.providers import resolved_base_url, resolved_model
from stacksprout.security import validate_provider_base_url

MAX_ERROR_CHARS = 300


class LLMError(RuntimeError):
    """Upstream rejected the call (bad key, unknown model, quota, ...)."""


async def _guard_endpoint(endpoint: str, *, allow_local: bool) -> None:
    """Refuse an endpoint that is not what the operator declared it to be.

    ``validate_provider_base_url`` rejects scheme abuse and cloud-metadata hosts on every
    call. When the deployment forbids local provider URLs, the host must additionally
    resolve exclusively to public addresses, which closes the DNS-rebinding path to an
    internal service. Self-hosted Ollama/vLLM therefore needs
    ``allow_local_provider_urls`` to stay on (the default outside demo mode).
    """
    try:
        validate_provider_base_url(endpoint, allow_local=allow_local)
    except ValueError as exc:
        raise LLMError(str(exc)) from exc
    if urlparse(endpoint).username or urlparse(endpoint).password:
        # Credentials in the URL would be sent to whatever host the operator typed, and
        # they end up in logs on both sides. The key belongs in STACKSPROUT_LLM_API_KEY.
        raise LLMError("The model endpoint must not embed credentials; use the API key setting.")
    if allow_local:
        return
    try:
        # Model servers routinely listen on non-standard ports, so the port whitelist
        # that guards page fetches does not apply here.
        await public_addresses(public_url(endpoint, standard_ports_only=False))
    except ValueError as exc:
        raise LLMError(f"The model endpoint is not reachable as a public host: {exc}") from exc


def _endpoint(cfg: LLMModelConfig, path: str) -> str:
    base = resolved_base_url(cfg)
    if not base:
        raise LLMError("No model endpoint is configured (STACKSPROUT_LLM_BASE_URL).")
    if base.endswith(("/chat/completions", "/models")):
        base = base.rsplit("/", 1)[0]
    return f"{base}/{path.lstrip('/')}"


def _headers(cfg: LLMModelConfig) -> dict[str, str]:
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if key := cfg.resolved_api_key():
        headers["Authorization"] = f"Bearer {key}"
    return headers


def _payload(cfg: LLMModelConfig, messages: list[dict[str, Any]], *, stream: bool) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": resolved_model(cfg),
        "messages": messages,
        "stream": stream,
    }
    if stream:
        # Ask for usage on the final chunk where the provider supports it.
        payload["stream_options"] = {"include_usage": True}
    return payload


def _usage(body: dict[str, Any]) -> tuple[int, int]:
    usage = body.get("usage") or {}
    return int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)


def _upstream_error(status: int, detail: str) -> LLMError:
    if status in {401, 403}:
        return LLMError("The model provider rejected the configured credentials.")
    if status == 404:
        return LLMError("The model provider does not expose this model or endpoint.")
    if status == 429:
        return LLMError("The model provider is rate limiting this deployment.")
    return LLMError(f"The model provider returned HTTP {status}: {detail[:MAX_ERROR_CHARS]}")


async def complete(
    cfg: LLMModelConfig, messages: list[dict[str, Any]], *, allow_local: bool = False
) -> dict[str, Any]:
    endpoint = _endpoint(cfg, "chat/completions")
    await _guard_endpoint(endpoint, allow_local=allow_local)
    async with httpx.AsyncClient(timeout=cfg.timeout_seconds, trust_env=False) as client:
        res = await client.post(endpoint, headers=_headers(cfg), json=_payload(cfg, messages, stream=False))
        if res.status_code >= 400:
            raise _upstream_error(res.status_code, res.text)
        body = res.json()

    choice = (body.get("choices") or [{}])[0].get("message") or {}
    prompt_tokens, output_tokens = _usage(body)
    return {
        "content": choice.get("content") or "",
        "model": body.get("model") or resolved_model(cfg),
        "prompt_tokens": prompt_tokens,
        "output_tokens": output_tokens,
        "estimated": not bool(body.get("usage")),
    }


async def stream(
    cfg: LLMModelConfig, messages: list[dict[str, Any]], *, allow_local: bool = False
) -> AsyncIterator[dict[str, Any]]:
    """Yield ``{"delta": str}`` chunks and a final ``{"usage": {...}}`` frame."""
    endpoint = _endpoint(cfg, "chat/completions")
    await _guard_endpoint(endpoint, allow_local=allow_local)
    async with (
        httpx.AsyncClient(timeout=cfg.timeout_seconds, trust_env=False) as client,
        client.stream(
            "POST", endpoint, headers=_headers(cfg), json=_payload(cfg, messages, stream=True)
        ) as res,
    ):
        if res.status_code >= 400:
            detail = (await res.aread()).decode("utf-8", "ignore")
            raise _upstream_error(res.status_code, detail)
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


async def list_models(cfg: LLMModelConfig, *, allow_local: bool = False) -> list[str]:
    """Ask the provider for its model ids; an unsupported endpoint is not an error."""
    endpoint = _endpoint(cfg, "models")
    await _guard_endpoint(endpoint, allow_local=allow_local)
    async with httpx.AsyncClient(timeout=min(cfg.timeout_seconds, 15.0), trust_env=False) as client:
        res = await client.get(endpoint, headers=_headers(cfg))
        if res.status_code >= 400:
            raise _upstream_error(res.status_code, res.text)
        body = res.json()
    rows = body.get("data") if isinstance(body, dict) else None
    if not isinstance(rows, list):
        return []
    return sorted(
        str(row["id"]) for row in rows if isinstance(row, dict) and isinstance(row.get("id"), str)
    )
