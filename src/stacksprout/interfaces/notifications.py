"""Transactional email that is safe to skip.

The template ships without an SMTP server, so every call site must still work: an
unconfigured mailer returns the same link a mail would have carried, and the caller
shows it in the UI. That keeps invitation, verification and reset flows usable on a
fresh clone instead of failing at the first send.
"""

from __future__ import annotations

import logging
from urllib.parse import quote

from fastapi import Request

from stacksprout import mail_templates
from stacksprout.identity import load_identity, send_email
from stacksprout.interfaces.origin import resolve_public_origin
from stacksprout.service import StackSproutService

logger = logging.getLogger(__name__)


async def maybe_send_invite(
    svc: StackSproutService,
    request: Request,
    *,
    email: str,
    token: str,
    role: str,
    workspace: str,
    existing_user: bool = False,
) -> tuple[str, bool]:
    """Return the invite URL and whether it was actually mailed."""
    config = await load_identity(svc.storage)
    base = await resolve_public_origin(svc, request)
    path = "/people" if existing_user else "/login"
    invite_url = f"{base}{path}?invite={quote(token)}"
    if not config["smtp"]["enabled"] or not token:
        return invite_url, False
    subject, text, html = mail_templates.render_invite_email(
        workspace=workspace, role=role, invite_url=invite_url
    )
    try:
        await send_email(config, to=email, subject=subject, text=text, html=html)
    except Exception as exc:  # a mail outage must not lose the invitation
        logger.warning("Invitation email to %s failed: %s", email, exc)
        return invite_url, False
    return invite_url, True
