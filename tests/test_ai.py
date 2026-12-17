"""The optional AI module: provider resolution, endpoint guarding and conversation CRUD.

No test here talks to a real model server; the network-facing surface is exercised through
the guard, which is where the security-relevant behaviour lives.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from starlette.requests import ClientDisconnect

from deltaseed.auth import SESSION_COOKIE_NAME
from deltaseed.config import DeltaSeedConfig, LLMModelConfig
from deltaseed.features.ai.client import LLMError, _guard_endpoint, _usage
from deltaseed.features.ai.providers import resolved_base_url, resolved_model
from deltaseed.interfaces.api import create_app


def _cfg(**kwargs: str) -> LLMModelConfig:
    return LLMModelConfig(**kwargs)  # type: ignore[arg-type]


# --- provider resolution -------------------------------------------------


def test_preset_supplies_base_url_and_model() -> None:
    cfg = _cfg(provider="deepseek", base_url="", model="", default_model="")
    assert resolved_base_url(cfg) == "https://api.deepseek.com/v1"
    assert resolved_model(cfg) == "deepseek-chat"


def test_explicit_configuration_wins_over_the_preset() -> None:
    cfg = _cfg(provider="deepseek", base_url="https://gateway.example.com/v1/", model="")
    assert resolved_base_url(cfg) == "https://gateway.example.com/v1"
    assert resolved_model(cfg) == "deepseek-chat"


def test_default_model_beats_the_legacy_model_field() -> None:
    cfg = _cfg(model="gpt-4o-mini", default_model="gpt-4o")
    assert resolved_model(cfg) == "gpt-4o"


def test_provider_none_resolves_to_nothing_even_with_a_stale_base_url() -> None:
    cfg = _cfg(provider="none", base_url="https://api.openai.com/v1")
    assert resolved_base_url(cfg) == ""
    assert resolved_model(cfg) == ""


# --- endpoint guard ------------------------------------------------------


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://169.254.169.254/v1/chat/completions",
        "http://metadata.google.internal/v1/chat/completions",
        "file:///etc/passwd",
        "https://user:pass@api.openai.com/v1/chat/completions",
    ],
)
async def test_guard_rejects_metadata_and_malformed_endpoints(endpoint: str) -> None:
    with pytest.raises(LLMError):
        await _guard_endpoint(endpoint, allow_local=True)


async def test_guard_allows_loopback_only_when_local_urls_are_permitted() -> None:
    endpoint = "http://127.0.0.1:11434/v1/chat/completions"
    await _guard_endpoint(endpoint, allow_local=True)
    with pytest.raises(LLMError):
        await _guard_endpoint(endpoint, allow_local=False)


async def test_guard_rejects_a_private_host_when_local_urls_are_forbidden() -> None:
    with pytest.raises(LLMError):
        await _guard_endpoint("http://10.0.0.5:8000/v1/chat/completions", allow_local=False)


# --- routes --------------------------------------------------------------

# A metadata host is refused by the guard, so every route below fails before any socket
# is opened while the module itself stays mounted.
BLOCKED_BASE_URL = "http://169.254.169.254/v1"


@pytest.fixture
async def ai_app(tmp_path: Path) -> AsyncIterator[FastAPI]:
    cfg = DeltaSeedConfig()
    cfg.storage.backend = "sqlite"
    cfg.storage.sqlite_path = str(tmp_path / "ai.sqlite")
    cfg.storage.cas_dir = str(tmp_path / "blobs")
    cfg.server.serve_frontend_dist = False
    cfg.auth.allow_open_signup = True
    cfg.models.llm.enabled = True
    cfg.models.llm.provider = "openai_compat"
    cfg.models.llm.base_url = BLOCKED_BASE_URL
    app = create_app(config=cfg)
    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
async def ai_client(ai_app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=ai_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


async def _register(client: httpx.AsyncClient) -> None:
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner@example.com",
            "username": "owner",
            "password": "secret123",
            "accept_terms": True,
            "terms_version": "v1",
        },
    )
    assert res.status_code == 200, res.text


async def test_provider_none_unmounts_the_module(tmp_path: Path) -> None:
    cfg = DeltaSeedConfig()
    cfg.storage.sqlite_path = str(tmp_path / "off.sqlite")
    cfg.storage.cas_dir = str(tmp_path / "blobs-off")
    cfg.server.serve_frontend_dist = False
    cfg.models.llm.enabled = True
    cfg.models.llm.provider = "none"
    app = create_app(config=cfg)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            assert (await client.get("/api/v1/chat/models")).status_code == 404


async def test_chat_routes_require_an_actor(ai_client: httpx.AsyncClient) -> None:
    assert (await ai_client.get("/api/v1/chat/models")).status_code == 401
    assert (await ai_client.get("/api/v1/chat/conversations")).status_code == 401


async def test_conversations_round_trip_without_a_rag_collection(
    ai_client: httpx.AsyncClient,
) -> None:
    await _register(ai_client)

    created = await ai_client.post("/api/v1/chat/conversations", json={"title": "First"})
    assert created.status_code == 200, created.text
    conversation = created.json()
    assert conversation["title"] == "First"
    assert "collection_name" not in conversation

    listed = await ai_client.get("/api/v1/chat/conversations")
    assert [item["conversation_id"] for item in listed.json()] == [conversation["conversation_id"]]

    fetched = await ai_client.get(f"/api/v1/chat/conversations/{conversation['conversation_id']}")
    assert fetched.json()["messages"] == []

    deleted = await ai_client.delete(
        f"/api/v1/chat/conversations/{conversation['conversation_id']}"
    )
    assert deleted.json() == {"deleted": True}
    assert (await ai_client.get("/api/v1/chat/conversations")).json() == []


async def test_a_conversation_is_invisible_to_another_workspace(ai_client: httpx.AsyncClient) -> None:
    await _register(ai_client)
    created = await ai_client.post("/api/v1/chat/conversations", json={"title": "Private"})
    conversation_id = created.json()["conversation_id"]

    other = await ai_client.post("/api/v1/tenants", json={"name": "Other", "plan": "team"})
    assert other.status_code == 200, other.text
    other_id = other.json()["tenant_id"]

    key = await ai_client.post(
        f"/api/v1/workspaces/{other_id}/api-keys",
        json={"name": "probe", "scopes": ["chat:use"]},
    )
    assert key.status_code == 200, key.text
    headers = {"Authorization": f"Bearer {key.json()['plaintext']}"}

    assert (
        await ai_client.get(f"/api/v1/chat/conversations/{conversation_id}", headers=headers)
    ).status_code == 404
    assert (await ai_client.get("/api/v1/chat/conversations", headers=headers)).json() == []


async def test_models_route_reports_a_blocked_endpoint_instead_of_calling_out(
    ai_client: httpx.AsyncClient,
) -> None:
    await _register(ai_client)
    res = await ai_client.get("/api/v1/chat/models")
    assert res.status_code == 502
    assert "169.254.169.254" in res.json()["detail"]


async def test_completion_fails_at_the_guard_before_any_upstream_call(
    ai_client: httpx.AsyncClient,
) -> None:
    await _register(ai_client)
    res = await ai_client.post(
        "/api/v1/chat/completions", json={"messages": [{"role": "user", "content": "hi"}]}
    )
    assert res.status_code == 502


async def test_streaming_completion_reports_the_guard_failure_as_an_sse_error(
    ai_client: httpx.AsyncClient,
) -> None:
    await _register(ai_client)
    res = await ai_client.post(
        "/api/v1/chat/completions",
        json={"messages": [{"role": "user", "content": "hi"}], "stream": True},
    )
    assert res.status_code == 200
    frames = [line for line in res.text.splitlines() if line.startswith("data:")]
    assert any('"error"' in frame for frame in frames)
    usage = (await ai_client.get("/api/v1/usage/summary")).json()
    assert usage["totals"]["events"] == 0


def test_provider_usage_distinguishes_reported_zero_from_an_omitted_count() -> None:
    assert _usage({"usage": {"completion_tokens": 0}}) == {"output_tokens": 0}


async def test_partial_stream_and_retry_are_counted_as_separate_calls(
    ai_client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _register(ai_client)
    created = await ai_client.post("/api/v1/chat/conversations", json={"title": "Retry"})
    conversation_id = created.json()["conversation_id"]
    attempts = 0

    async def stream(*_args, **_kwargs):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            yield {"delta": "partial"}
            raise LLMError("The connection to the model provider failed.")
        yield {"delta": "complete"}
        yield {"usage": {"prompt_tokens": 7, "output_tokens": 0}}

    monkeypatch.setattr("deltaseed.features.ai.router.stream", stream)
    payload = {
        "messages": [{"role": "user", "content": "test"}],
        "stream": True,
        "conversation_id": conversation_id,
    }
    failed = await ai_client.post("/api/v1/chat/completions", json=payload)
    assert '"delta": "partial"' in failed.text and '"error"' in failed.text
    assert "[DONE]" not in failed.text
    detail_path = f"/api/v1/chat/conversations/{conversation_id}"
    assert (await ai_client.get(detail_path)).json()["messages"] == []

    retried = await ai_client.post("/api/v1/chat/completions", json=payload)
    assert "[DONE]" in retried.text
    stored = (await ai_client.get(detail_path)).json()["messages"]
    assert [message["content"] for message in stored] == ["test", "complete"]

    usage = (await ai_client.get("/api/v1/usage/summary")).json()
    assert usage["totals"] == {"events": 2, "prompt_tokens": 8, "output_tokens": 2, "total_tokens": 10}
    assert usage["estimated_events"] == 1
    day, = usage["by_day"]
    assert {key: day[key] for key in usage["totals"]} == usage["totals"]


async def test_successful_completion_records_provider_reported_zero_tokens(
    ai_client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _register(ai_client)

    async def complete(*_args, **_kwargs):
        return {"content": "complete", "model": "test", "usage": {"prompt_tokens": 0, "output_tokens": 0}}

    monkeypatch.setattr("deltaseed.features.ai.router.complete", complete)
    result = await ai_client.post(
        "/api/v1/chat/completions", json={"messages": [{"role": "user", "content": "test"}]},
    )
    assert result.status_code == 200, result.text
    assert result.json()["usage"] == {"prompt_tokens": 0, "output_tokens": 0}
    usage = (await ai_client.get("/api/v1/usage/summary")).json()
    assert usage["totals"]["events"] == 1 and usage["estimated_events"] == 0


@pytest.mark.parametrize("spec_version", ["2.3", "2.4"])
async def test_client_disconnect_closes_upstream_and_counts_observed_output(
    ai_app: FastAPI, ai_client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, spec_version: str,
) -> None:
    await _register(ai_client)
    disconnected = asyncio.Event()
    closed = asyncio.Event()

    async def stream(*_args, **_kwargs):
        try:
            yield {"delta": "partial"}
            await asyncio.Future()
        finally:
            closed.set()

    monkeypatch.setattr("deltaseed.features.ai.router.stream", stream)
    body = json.dumps({"messages": [{"role": "user", "content": "test"}], "stream": True}).encode()
    request_sent = False

    async def receive():
        nonlocal request_sent
        if not request_sent:
            request_sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        await disconnected.wait()
        return {"type": "http.disconnect"}

    async def send(message):
        if b'"delta"' in message.get("body", b""):
            if spec_version == "2.4":
                raise OSError("Client disconnected")
            disconnected.set()

    token = ai_client.cookies[SESSION_COOKIE_NAME]
    request = ai_app({
        "type": "http", "asgi": {"version": "3.0", "spec_version": spec_version},
        "http_version": "1.1", "method": "POST", "scheme": "http",
        "path": "/api/v1/chat/completions", "query_string": b"", "root_path": "",
        "headers": [(b"content-type", b"application/json"), (b"authorization", f"Bearer {token}".encode())],
    }, receive, send)
    if spec_version == "2.4":
        with pytest.raises(ClientDisconnect):
            await asyncio.wait_for(request, timeout=5)
    else:
        await asyncio.wait_for(request, timeout=5)

    assert closed.is_set()
    totals = (await ai_client.get("/api/v1/usage/summary")).json()["totals"]
    assert totals == {"events": 1, "prompt_tokens": 1, "output_tokens": 2, "total_tokens": 3}
