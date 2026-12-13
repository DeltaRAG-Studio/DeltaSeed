"""Resolve the origin this deployment is reachable at.

Redirect URIs, invite links and OAuth callbacks all need an absolute origin. Only the
operator knows the canonical host, so a configured value always wins; a loopback-bound
instance may fall back to the request origin so nothing has to be configured locally.
"""

from __future__ import annotations

from urllib.parse import urlsplit

import httpx

from stacksprout.identity import load_identity
from stacksprout.service import StackSproutService

_LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


def normalise_origin(value: str) -> str:
    """Accept only a bare origin: no path, query, fragment, credentials or spaces."""
    candidate = (value or "").strip()
    if not candidate:
        return ""
    try:
        url = httpx.URL(candidate)
        parts = urlsplit(candidate)
    except (httpx.InvalidURL, ValueError):
        return ""
    if (
        not url.host
        or url.userinfo
        or parts.path not in {"", "/"}
        or "?" in candidate
        or "#" in candidate
        or any(char.isspace() or ord(char) < 32 for char in candidate)
    ):
        return ""
    if url.scheme != "https" and not (url.scheme == "http" and url.host in _LOOPBACK_HOSTS):
        return ""
    return str(url).rstrip("/")


async def resolve_public_origin(svc: StackSproutService, request=None) -> str:
    for candidate in (
        svc.cfg.sso.public_base_url,
        (await load_identity(svc.storage)).get("public_base_url", ""),
    ):
        base = normalise_origin(candidate)
        if base:
            return base
    if request is not None and svc.cfg.server.is_loopback_bound():
        return normalise_origin(str(request.base_url))
    return ""
