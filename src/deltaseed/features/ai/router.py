"""Optional AI module routes: conversations and completions."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncGenerator
from contextlib import aclosing
from typing import Any, Literal

from anyio import CancelScope
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from starlette.types import Send

from deltaseed.engine.usage import estimate_many, estimate_tokens
from deltaseed.features.ai.client import LLMError, complete, list_models, stream
from deltaseed.features.ai.providers import resolved_model
from deltaseed.interfaces.deps import RequestAccess
from deltaseed.service import DeltaSeedService


class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=32_000)


class CompletionRequest(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=100)
    conversation_id: str | None = None
    stream: bool = False


class ConversationRequest(BaseModel):
    title: str = Field(default="New chat", max_length=120)


class _ChatStreamResponse(StreamingResponse):
    body_iterator: AsyncGenerator[bytes, None]

    async def stream_response(self, send: Send) -> None:
        # A disconnect can happen in send(), while the generator is suspended at yield.
        async with aclosing(self.body_iterator):
            await super().stream_response(send)


def _token_counts(
    reported: dict[str, int], messages: list[dict[str, Any]], text: str,
) -> tuple[int, int, bool]:
    prompt = reported.get("prompt_tokens")
    output = reported.get("output_tokens")
    return (
        estimate_many([message["content"] for message in messages]) if prompt is None else prompt,
        estimate_tokens(text) if output is None else output,
        prompt is None or output is None,
    )


def create_router(svc: DeltaSeedService, access: RequestAccess) -> APIRouter:
    router = APIRouter(prefix="/api/v1/chat", tags=["ai"])
    # One switch for the whole module: demo mode pins this off so a public deployment
    # cannot be used to reach a model server on the operator's private network.
    allow_local = svc.cfg.server.allow_local_provider_urls

    @router.get("/models")
    async def models(request: Request) -> dict[str, Any]:
        await access.authorize_programmatic(request, scope="chat:use")
        cfg = svc.cfg.models.llm
        try:
            available = await list_models(cfg, allow_local=allow_local)
        except LLMError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return {
            "provider": cfg.provider,
            "default_model": resolved_model(cfg),
            "configured": sorted({*cfg.extra_models, *available}),
        }

    @router.get("/conversations")
    async def list_conversations(request: Request) -> list[dict[str, Any]]:
        ctx = await access.authorize_programmatic(request, scope="chat:use")
        return await svc.storage.list_conversations(tenant_id=ctx["tenant_id"])

    @router.post("/conversations")
    async def create_conversation(body: ConversationRequest, request: Request) -> dict[str, Any]:
        ctx = await access.authorize_programmatic(request, scope="chat:use")
        user = ctx.get("user") or {}
        return await svc.storage.create_conversation(
            conversation_id=f"cv_{uuid.uuid4().hex[:16]}",
            title=body.title,
            model=resolved_model(svc.cfg.models.llm),
            tenant_id=ctx["tenant_id"],
            owner_user_id=user.get("user_id", ""),
        )

    @router.get("/conversations/{conversation_id}")
    async def get_conversation(conversation_id: str, request: Request) -> dict[str, Any]:
        ctx = await access.authorize_programmatic(request, scope="chat:use")
        conv = await svc.storage.get_conversation(conversation_id)
        if conv is None or conv["tenant_id"] != ctx["tenant_id"]:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        messages = await svc.storage.list_chat_messages(conversation_id)
        return {**conv, "messages": messages}

    @router.delete("/conversations/{conversation_id}")
    async def delete_conversation(conversation_id: str, request: Request) -> dict[str, Any]:
        ctx = await access.authorize_programmatic(request, scope="chat:use")
        conv = await svc.storage.get_conversation(conversation_id)
        if conv is None or conv["tenant_id"] != ctx["tenant_id"]:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        await svc.storage.delete_conversation(conversation_id)
        return {"deleted": True}

    @router.post("/completions")
    async def completions(body: CompletionRequest, request: Request) -> Any:
        ctx = await access.authorize_programmatic(request, scope="chat:use")
        cfg = svc.cfg.models.llm
        tenant_id = ctx["tenant_id"]
        messages = [message.model_dump() for message in body.messages]

        conversation_id = body.conversation_id
        if conversation_id:
            conv = await svc.storage.get_conversation(conversation_id)
            if conv is None or conv["tenant_id"] != tenant_id:
                raise HTTPException(status_code=404, detail="Conversation not found.")
            messages = [
                {"role": m["role"], "content": m["content"]}
                for m in await svc.storage.list_chat_messages(conversation_id)
            ] + messages

        if body.stream:
            return _ChatStreamResponse(
                _stream_reply(svc, tenant_id, conversation_id, messages, allow_local=allow_local),
                media_type="text/event-stream",
                headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
            )

        try:
            result = await complete(cfg, messages, allow_local=allow_local)
        except LLMError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        prompt_tokens, output_tokens, estimated = _token_counts(
            result["usage"], messages, result["content"],
        )
        await svc.usage.record(
            source="chat.completion",
            provider=cfg.provider,
            model=result["model"],
            operation="chat",
            tenant_id=tenant_id,
            prompt_tokens=prompt_tokens,
            output_tokens=output_tokens,
            estimated=estimated,
            count_call=True,
            ref_id=conversation_id or "",
        )
        await _persist(svc, conversation_id, messages[-1], result["content"])
        return {
            "message": {"role": "assistant", "content": result["content"]},
            "model": result["model"],
            "usage": {"prompt_tokens": prompt_tokens, "output_tokens": output_tokens},
        }

    async def _stream_reply(
        svc: DeltaSeedService,
        tenant_id: str,
        conversation_id: str | None,
        messages: list[dict[str, Any]],
        *,
        allow_local: bool,
    ) -> AsyncGenerator[bytes, None]:
        chunks: list[str] = []
        usage: dict[str, int] = {}
        error = None
        upstream = stream(svc.cfg.models.llm, messages, allow_local=allow_local)
        try:
            async for frame in upstream:
                if "usage" in frame:
                    usage.update(frame["usage"])
                    continue
                chunks.append(frame["delta"])
                yield f"data: {json.dumps({'delta': frame['delta']}, ensure_ascii=False)}\n\n".encode()
        except LLMError as exc:
            error = str(exc)
        finally:
            # Closing the response cancels its task. Finish accounting for any output
            # we observed without keeping the model request alive.
            with CancelScope(shield=True):
                try:
                    await upstream.aclose()
                finally:
                    if chunks or usage:
                        prompt_tokens, output_tokens, estimated = _token_counts(
                            usage, messages, "".join(chunks),
                        )
                        await svc.usage.record(
                            source="chat.stream",
                            provider=svc.cfg.models.llm.provider,
                            model=resolved_model(svc.cfg.models.llm),
                            operation="chat",
                            tenant_id=tenant_id,
                            prompt_tokens=prompt_tokens,
                            output_tokens=output_tokens,
                            estimated=estimated,
                            count_call=True,
                            ref_id=conversation_id or "",
                        )
        if error is not None:
            yield f"data: {json.dumps({'error': error})}\n\n".encode()
            return
        await _persist(svc, conversation_id, messages[-1], "".join(chunks))
        yield b"data: [DONE]\n\n"

    return router


async def _persist(
    svc: DeltaSeedService,
    conversation_id: str | None,
    user_message: dict[str, Any],
    reply: str,
) -> None:
    """Store both sides of the turn when the caller bound a conversation."""
    if not conversation_id or not reply:
        return
    await svc.storage.append_chat_message(
        message_id=f"m_{uuid.uuid4().hex[:16]}",
        conversation_id=conversation_id,
        role="user",
        content=user_message.get("content", ""),
    )
    await svc.storage.append_chat_message(
        message_id=f"m_{uuid.uuid4().hex[:16]}",
        conversation_id=conversation_id,
        role="assistant",
        content=reply,
    )
