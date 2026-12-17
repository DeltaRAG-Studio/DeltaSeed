"""Backend-agnostic storage guarantees."""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from psycopg import AsyncConnection, sql
from psycopg.conninfo import make_conninfo

from deltaseed.storage.base import StorageBackend
from deltaseed.storage.postgres import PostgresStorage
from deltaseed.storage.sqlite import SqliteStorage
from deltaseed.storage.tenant_context import tenant_scope


@asynccontextmanager
async def postgres_schema() -> AsyncIterator[tuple[str, str]]:
    dsn = os.environ.get("DELTASEED_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("Set DELTASEED_TEST_POSTGRES_DSN to run PostgreSQL contracts")

    schema = f"contract_{uuid4().hex}"
    async with await AsyncConnection.connect(dsn, autocommit=True) as conn:
        await conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            yield make_conninfo(dsn, options=f"-c search_path={schema}"), schema
        finally:
            await conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


@pytest.fixture(params=["sqlite", "postgres"])
async def storage(request: pytest.FixtureRequest, tmp_path: Path) -> AsyncIterator[StorageBackend]:
    async with AsyncExitStack() as resources:
        backend: StorageBackend
        if request.param == "sqlite":
            backend = SqliteStorage(tmp_path / "contract.db")
        else:
            dsn, _ = await resources.enter_async_context(postgres_schema())
            backend = PostgresStorage(dsn)
        await backend.init()
        resources.push_async_callback(backend.close)
        yield backend


@pytest.fixture
async def postgres_rls_schema() -> AsyncIterator[tuple[str, str]]:
    async with postgres_schema() as schema:
        yield schema


async def test_settings_round_trip_and_optimistic_lock(storage: StorageBackend) -> None:
    assert await storage.get_setting("missing") is None

    stamp = await storage.put_setting("doc", {"version": 1})
    assert isinstance(stamp, datetime)
    assert await storage.get_setting("doc") == ({"version": 1}, stamp)

    stale = stamp - timedelta(microseconds=1)
    assert await storage.compare_and_put_setting("doc", {"version": 2}, stale) is False
    assert await storage.compare_and_put_setting("doc", {"version": 2}, stamp) is True
    assert await storage.compare_and_put_setting("doc", {"version": 3}, None) is False
    value, _ = await storage.get_setting("doc")
    assert value == {"version": 2}


async def test_concurrent_setting_updates_have_one_winner(storage: StorageBackend) -> None:
    stamp = await storage.put_setting("doc", {"version": 0})
    candidates = [{"version": 1}, {"version": 2}]
    results = await asyncio.gather(
        *(storage.compare_and_put_setting("doc", candidate, stamp) for candidate in candidates)
    )

    assert results.count(True) == 1
    value, _ = await storage.get_setting("doc")
    assert value == candidates[results.index(True)]


async def test_api_key_and_usage_round_trip(storage: StorageBackend) -> None:
    record = await storage.create_api_key(
        key_id="k1", name="ci", key_hash="hash-1", prefix="ds_abc",
        tenant_id="default", created_by="u1", scopes=["usage:read"],
    )
    assert record["scopes"] == ["usage:read"]

    found = await storage.get_api_key_by_hash("hash-1")
    assert found and found["key_id"] == "k1"

    assert await storage.revoke_api_key("k1", "other") is False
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


async def test_conversation_store_is_tenant_scoped(storage: StorageBackend) -> None:
    await storage.create_conversation(
        conversation_id="c1", title="Hi", tenant_id="t1", owner_user_id="u1",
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


async def test_postgres_rls_filters_usage_for_application_role(
    postgres_rls_schema: tuple[str, str],
) -> None:
    dsn, schema = postgres_rls_schema
    role = f"contract_app_{uuid4().hex}"
    role_name = sql.Identifier(role)
    backend = PostgresStorage(dsn, rls_enabled=True, rls_role=role, pool_max_size=1)
    await backend.init()
    try:
        async with await AsyncConnection.connect(dsn, autocommit=True) as conn:
            await conn.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(role_name))
            try:
                await conn.execute(
                    sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(
                        sql.Identifier(schema), role_name,
                    ),
                )
                await conn.execute(sql.SQL("GRANT SELECT ON usage_events TO {}").format(role_name))
                await conn.execute(
                    "INSERT INTO usage_events (event_id, tenant_id, source, created_at) "
                    "VALUES ('e1', 'team-a', 'fixture', now()), ('e2', 'team-b', 'fixture', now())",
                )
                for tenant, event in [("team-a", "e1"), ("team-b", "e2"), ("team-a", "e1")]:
                    async with tenant_scope(tenant), backend.acquire() as app_conn:
                        cursor = await app_conn.execute("SELECT current_user")
                        assert await cursor.fetchone() == {"current_user": role}
                        cursor = await app_conn.execute("SELECT event_id FROM usage_events")
                        assert await cursor.fetchall() == [{"event_id": event}]
            finally:
                await conn.execute(sql.SQL("DROP OWNED BY {}").format(role_name))
                await conn.execute(sql.SQL("DROP ROLE {}").format(role_name))
    finally:
        await backend.close()
