"""Cleanup hook for conversations removed together with a workspace."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from stacksprout.service import StackSproutService

log = logging.getLogger(__name__)


async def delete_chat_with_previews(svc: StackSproutService, conversation_id: str) -> None:
    """Delete a conversation and any uploaded attachments belonging to it."""
    conv = await svc.storage.get_conversation(conversation_id)
    await svc.storage.delete_conversation_share(conversation_id)
    await svc.storage.delete_blob_acls_for_resource("conversation", conversation_id)
    deleted = await svc.storage.delete_conversation(conversation_id)
    if not deleted and conv is None:
        log.debug("Conversation %s already gone", conversation_id)
