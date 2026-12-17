"""A deterministic tool example that meters calls without storing submitted text."""

from __future__ import annotations

from pydantic import BaseModel

from deltaseed.engine.usage import UsageRecorder


class TextStats(BaseModel):
    characters: int
    lines: int


async def analyze_text(text: str, *, tenant_id: str, usage: UsageRecorder) -> TextStats:
    stats = TextStats(characters=len(text), lines=len(text.splitlines()))
    await usage.record(
        tenant_id=tenant_id,
        source="agent_example",
        model="text-stats",
        operation="count_text",
        estimated=False,
        count_call=True,
    )
    return stats
