"""Backend-agnostic storage guarantees."""

from __future__ import annotations

from datetime import UTC, datetime

from stacksprout.storage.sqlite import SqliteStorage


async def test_settings_round_trip_and_optimistic_lock(tmp_path) -> None:
    storage = SqliteStorage(tmp_path / "contract.db")
    await storage.init()
    try:
        assert await storage.get_setting("missing") is None

        stamp = await storage.put_setting("doc", {"version": 1})
        assert isinstance(stamp, datetime)

        value, current = await storage.get_setting("doc")
        assert value == {"version": 1}
        assert current == stamp

        # Stale write is rejected, fresh write with the right version succeeds.
        assert await storage.compare_and_put_setting("doc", {"version": 2}, datetime.now(UTC)) is False
        assert await storage.compare_and_put_setting("doc", {"version": 2}, current) is True
        assert (await storage.get_setting("doc"))[0] == {"version": 2}

        # Creating a key that already exists must not silently overwrite.
        assert await storage.compare_and_put_setting("doc", {"version": 3}, None) is False
    finally:
        await storage.close()


async def test_api_key_and_usage_round_trip(tmp_path) -> None:
    storage = SqliteStorage(tmp_path / "keys.db")
    await storage.init()
    try:
        record = await storage.create_api_key(
            key_id="k1", name="ci", key_hash="hash-1", prefix="ss_abc",
            tenant_id="default", created_by="u1", scopes=["usage:read"],
        )
        assert record["scopes"] == ["usage:read"]

        found = await storage.get_api_key_by_hash("hash-1")
        assert found and found["key_id"] == "k1"

        assert await storage.revoke_api_key("k1", "default") is True
        assert await storage.revoke_api_key("k1", "default") is False
        assert (await storage.get_api_key_by_hash("hash-1"))["revoked_at"] is not None

        await storage.record_usage([
            {
                "event_id": "e1", "tenant_id": "default", "user_id": "u1",
                "source": "test", "prompt_tokens": 5, "output_tokens": 5,
                "total_tokens": 10, "created_at": datetime.now(UTC).isoformat(),
            }
        ])
        rows = await storage.usage_rows("default", since="2000-01-01T00:00:00+00:00")
        assert len(rows) == 1 and rows[0]["total_tokens"] == 10
        assert await storage.usage_rows("other", since="2000-01-01T00:00:00+00:00") == []
    finally:
        await storage.close()


async def test_conversation_store_is_tenant_scoped(tmp_path) -> None:
    storage = SqliteStorage(tmp_path / "chat.db")
    await storage.init()
    try:
        await storage.create_conversation(
            conversation_id="c1", collection_name="default", title="Hi",
            tenant_id="t1", owner_user_id="u1",
        )
        assert await storage.find_conversation_owner("c1") == "t1"
        assert len(await storage.list_conversations(tenant_id="t1")) == 1
        assert await storage.list_conversations(tenant_id="t2") == []

        await storage.append_chat_message(
            message_id="m1", conversation_id="c1", role="user", content="hello",
        )
        messages = await storage.list_chat_messages("c1")
        assert messages[0]["content"] == "hello"

        await storage.delete_conversation("c1")
        assert await storage.get_conversation("c1") is None
    finally:
        await storage.close()
