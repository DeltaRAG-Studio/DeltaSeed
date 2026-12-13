"""Demo-mode guards and a bounded in-memory rate limiter.

The public demo build must never mutate durable workspace state. Routers call
`reject_in_demo_mode` before any administrative write, and login/registration
endpoints pass through `enforce_demo_rate_limit`.
"""

from __future__ import annotations

import ipaddress
import os
import time
from collections import deque
from typing import TYPE_CHECKING, Any

from fastapi import HTTPException, Request

if TYPE_CHECKING:
    from stacksprout.service import StackSproutService


class DemoRateLimiter:
    """Bounded in-memory sliding-window rate limiter for public endpoints."""

    def __init__(self, *, max_keys: int = 4096) -> None:
        self._buckets: dict[tuple[str, str], deque[float]] = {}
        self._max_keys = max_keys

    def check(
        self, bucket: str, key: str, *, limit: int, window_seconds: int = 60
    ) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - max(1, window_seconds)
        slot_key = (bucket, key)
        events = self._buckets.get(slot_key)
        if events is None:
            if len(self._buckets) >= self._max_keys:
                self._evict_stale(now, window_seconds)
            events = deque()
            self._buckets[slot_key] = events

        while events and events[0] <= cutoff:
            events.popleft()

        if len(events) >= max(1, limit):
            retry_after = max(1, int(events[0] + window_seconds - now) + 1)
            return False, retry_after

        events.append(now)
        return True, 0

    def _evict_stale(self, now: float, default_window: int) -> None:
        cutoff = now - max(60, default_window)
        stale = [k for k, dq in self._buckets.items() if not dq or dq[-1] <= cutoff]
        for k in stale:
            self._buckets.pop(k, None)
        if len(self._buckets) >= self._max_keys:
            for k in list(self._buckets.keys())[: max(1, self._max_keys // 4)]:
                self._buckets.pop(k, None)


def client_ip_from_request(
    request: Request, trusted_proxy_ips: tuple[str, ...] | None = None
) -> str:
    peer = request.client.host if request.client else "unknown"
    if trusted_proxy_ips is None:
        trusted_proxy_ips = tuple(
            ip.strip()
            for ip in os.getenv("STACKSPROUT_TRUSTED_PROXY_IPS", "").split(",")
            if ip.strip()
        )
    trusted = set(trusted_proxy_ips)
    if peer not in trusted:
        return peer[:64]
    forwarded = request.headers.get("x-forwarded-for") or request.headers.get("x-real-ip", "")
    for entry in reversed(forwarded.split(",")):
        try:
            ip = str(ipaddress.ip_address(entry.strip()))
        except ValueError:
            return peer[:64]
        if ip not in trusted:
            return ip
    return peer[:64]


def reject_in_demo_mode(service: StackSproutService, feature: str = "This action") -> None:
    """Raise HTTP 403 when demo mode forbids a configuration or write endpoint."""
    if service.cfg.demo.enabled:
        raise HTTPException(
            status_code=403, detail=f"{feature} is disabled in online demo mode."
        )


def enforce_demo_rate_limit(
    service: StackSproutService,
    request: Request,
    *,
    bucket: str,
    limit: int | None = None,
    window_seconds: int = 60,
) -> None:
    if not service.cfg.demo.enabled:
        return
    eff_limit = limit if limit is not None else service.cfg.demo.rate_limit_rpm
    allowed, retry_after = service.demo_limiter.check(
        bucket, client_ip_from_request(request), limit=eff_limit, window_seconds=window_seconds
    )
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Demo rate limit exceeded. Please retry in {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )


def demo_status_payload(service: StackSproutService) -> dict[str, Any]:
    demo = service.cfg.demo
    return {
        "enabled": demo.enabled,
        "workspace_name": demo.workspace_name,
        "reset_interval_hours": demo.reset_interval_hours,
        "readonly": True,
        "max_chat_turns": demo.max_chat_turns_per_session,
        "max_chat_message_chars": demo.max_chat_message_chars,
    }
