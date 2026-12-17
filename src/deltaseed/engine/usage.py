"""Token accounting for the optional AI module and any metered API call.

Providers rarely report exact usage, so where we cannot read numbers from the
response we estimate from the payload and flag the event ``estimated``. A usage
page built on this data never pretends to be an invoice.
"""

from __future__ import annotations

import logging
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
from typing import Any

from deltaseed.storage.base import StorageBackend
from deltaseed.storage.tenant_context import tenant_scope

logger = logging.getLogger(__name__)

_usage_actor: ContextVar[tuple[str, str]] = ContextVar("usage_actor", default=("", ""))


def bind_usage_actor(tenant_id: str, user_id: str) -> None:
    _usage_actor.set((tenant_id, user_id))


def usage_actor(tenant_id: str) -> str:
    actor_tenant, user_id = _usage_actor.get()
    return user_id if actor_tenant == tenant_id else ""


# Latin text averages ~4 characters per token; CJK is closer to 1.55 characters.
_LATIN_CHARS_PER_TOKEN = 4.0
_CJK_CHARS_PER_TOKEN = 1.55


def _is_cjk(ch: str) -> bool:
    code = ord(ch)
    return (
        0x4E00 <= code <= 0x9FFF
        or 0x3400 <= code <= 0x4DBF
        or 0x3040 <= code <= 0x30FF
        or 0xAC00 <= code <= 0xD7AF
        or 0xF900 <= code <= 0xFAFF
    )


def estimate_tokens(text: str | None) -> int:
    """Cheap, deterministic token estimate that does not need a tokenizer."""
    if not text:
        return 0
    cjk = sum(1 for ch in text if _is_cjk(ch))
    other = len(text) - cjk
    total = cjk / _CJK_CHARS_PER_TOKEN + other / _LATIN_CHARS_PER_TOKEN
    return max(1, round(total))


def estimate_many(texts: list[str] | None) -> int:
    return sum(estimate_tokens(text or "") for text in (texts or []))


class UsageRecorder:
    """Write-side helper shared by chat, API handlers and background jobs."""

    def __init__(self, storage: StorageBackend, *, offline: bool = False) -> None:
        self.storage = storage
        self.offline = offline

    async def record(
        self,
        *,
        source: str,
        provider: str = "",
        model: str = "",
        operation: str = "",
        tenant_id: str = "default",
        user_id: str | None = None,
        prompt_tokens: int = 0,
        output_tokens: int = 0,
        estimated: bool = True,
        ref_id: str = "",
        metadata: dict[str, Any] | None = None,
        created_at: datetime | None = None,
        count_call: bool = False,
    ) -> None:
        if prompt_tokens <= 0 and output_tokens <= 0 and not count_call:
            return
        event = {
            "event_id": uuid.uuid4().hex,
            "tenant_id": tenant_id or "default",
            "user_id": usage_actor(tenant_id) if user_id is None else user_id,
            "source": source,
            "provider": provider or "",
            "model": model or "",
            "operation": operation or "",
            "prompt_tokens": int(prompt_tokens),
            "output_tokens": int(output_tokens),
            "total_tokens": int(prompt_tokens) + int(output_tokens),
            "estimated": estimated,
            "ref_id": ref_id or "",
            "metadata": metadata or {},
            "created_at": (created_at or datetime.now(UTC)).isoformat(),
        }
        try:
            with tenant_scope(event["tenant_id"]):
                await self.storage.record_usage([event])
        except Exception as exc:  # accounting must never break a request
            logger.warning("Failed to record usage event: %s", exc)

    async def summary(
        self, tenant_id: str, *, days: int = 30, user_id: str = ""
    ) -> dict[str, Any]:
        """Aggregate token usage by source, model, user and day."""
        days = max(1, min(days, 365))
        midnight = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        since = (midnight - timedelta(days=days - 1)).isoformat()
        rows = await self.storage.usage_rows(tenant_id, since=since, user_id=user_id)

        totals = {
            "prompt_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
            "events": 0,
        }
        estimated_events = 0
        by_source: dict[str, dict[str, Any]] = {}
        by_model: dict[str, dict[str, Any]] = {}
        by_user: dict[str, dict[str, Any]] = {}
        by_day: dict[str, dict[str, Any]] = {}

        for row in rows:
            prompt = int(row.get("prompt_tokens") or 0)
            output = int(row.get("output_tokens") or 0)
            total = int(row.get("total_tokens") or 0)
            totals["prompt_tokens"] += prompt
            totals["output_tokens"] += output
            totals["total_tokens"] += total
            totals["events"] += 1
            if row.get("estimated"):
                estimated_events += 1

            source = str(row.get("source") or "unknown")
            model = str(row.get("model") or "unlabelled")
            actor = str(row.get("user_id") or "workspace")
            day = str(row.get("created_at") or "")[:10] or "-"
            for bucket, key in (
                (by_source, source),
                (by_model, model),
                (by_user, actor),
                (by_day, day),
            ):
                entry = bucket.setdefault(
                    key,
                    {"prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0, "events": 0},
                )
                entry["prompt_tokens"] += prompt
                entry["output_tokens"] += output
                entry["total_tokens"] += total
                entry["events"] += 1

        def _dump(bucket: dict[str, dict[str, Any]], field: str) -> list[dict[str, Any]]:
            return [
                {field: key, **value}
                for key, value in sorted(
                    bucket.items(), key=lambda kv: kv[1]["total_tokens"], reverse=True
                )
            ]

        return {
            "days": days,
            "since": since,
            "totals": totals,
            "estimated_events": estimated_events,
            "by_source": _dump(by_source, "source"),
            "by_model": _dump(by_model, "model"),
            "by_user": _dump(by_user, "user_id"),
            "by_day": sorted(_dump(by_day, "day"), key=lambda r: r["day"]),
        }
