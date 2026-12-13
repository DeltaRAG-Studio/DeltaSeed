"""Pluggable object store (local CAS vs S3-compatible) and event/cache bus.

A generated product usually needs uploaded files to survive a restart and, once it
runs more than one process, a shared stream bus for background work. Both are
optional and selected through configuration.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote, urlparse

import httpx

# ==============================================================================
# 1. Pluggable Object Store Contract (Local CAS vs RustFS / S3-Compatible)
# ==============================================================================


class BlobStore(ABC):
    """Content-addressable blob storage interface (LocalCAS or RustFS S3)."""

    backend_name: str

    @abstractmethod
    def put_bytes(self, data: bytes, ext: str = ".png") -> tuple[str, str, int]:
        """Store bytes content-addressed; return (uri, sha256, size_bytes)."""

    @abstractmethod
    def read_bytes(self, uri: str) -> bytes | None:
        ...

    @abstractmethod
    def delete_blob(self, uri: str) -> bool:
        ...

    @abstractmethod
    def stats(self) -> tuple[int, int]:
        ...


class RustFSBlobStore(BlobStore):
    """S3-compatible CAS blob adapter targeting RustFS (pure AWS SigV4 over httpx).

    Uses path-style S3 URLs (`{endpoint}/{bucket}/{key}`) compatible with RustFS/MinIO
    without requiring heavy SDKs at import time.
    """

    backend_name = "rustfs_s3"

    def __init__(
        self,
        *,
        endpoint_url: str,
        bucket: str,
        access_key: str,
        secret_key: str,
        region: str = "us-east-1",
        timeout: float = 15.0,
    ) -> None:
        self.endpoint_url = endpoint_url.rstrip("/")
        self.bucket = bucket.strip("/")
        self.access_key = access_key
        self.secret_key = secret_key
        self.region = region
        self.timeout = timeout

    def _sigv4_headers(
        self, method: str, key: str, payload: bytes, content_type: str = "application/octet-stream"
    ) -> tuple[str, dict[str, str]]:
        parsed = urlparse(self.endpoint_url)
        host = parsed.netloc
        clean_key = key.lstrip("/")
        canonical_uri = quote(f"/{self.bucket}/{clean_key}" if clean_key else f"/{self.bucket}", safe="/-._~")
        url = f"{self.endpoint_url}{canonical_uri}"

        now = datetime.now(UTC)
        amz_date = now.strftime("%Y%m%dT%H%M%SZ")
        date_stamp = now.strftime("%Y%m%d")
        payload_hash = hashlib.sha256(payload).hexdigest()

        headers = {
            "host": host,
            "x-amz-content-sha256": payload_hash,
            "x-amz-date": amz_date,
        }
        if method == "PUT":
            headers["content-type"] = content_type

        signed_keys = sorted(headers.keys())
        canonical_headers = "".join(f"{k}:{headers[k]}\n" for k in signed_keys)
        signed_headers = ";".join(signed_keys)
        canonical_request = (
            f"{method}\n{canonical_uri}\n\n{canonical_headers}\n{signed_headers}\n{payload_hash}"
        )

        scope = f"{date_stamp}/{self.region}/s3/aws4_request"
        string_to_sign = "\n".join(
            [
                "AWS4-HMAC-SHA256",
                amz_date,
                scope,
                hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
            ]
        )

        def _sign(k: bytes, msg: str) -> bytes:
            return hmac.new(k, msg.encode("utf-8"), hashlib.sha256).digest()

        k_date = _sign(f"AWS4{self.secret_key}".encode(), date_stamp)
        k_region = _sign(k_date, self.region)
        k_service = _sign(k_region, "s3")
        k_signing = _sign(k_service, "aws4_request")
        signature = hmac.new(
            k_signing, string_to_sign.encode("utf-8"), hashlib.sha256
        ).hexdigest()

        req_headers = {
            "X-Amz-Date": amz_date,
            "X-Amz-Content-Sha256": payload_hash,
            "Authorization": (
                f"AWS4-HMAC-SHA256 Credential={self.access_key}/{scope}, "
                f"SignedHeaders={signed_headers}, Signature={signature}"
            ),
        }
        if method == "PUT":
            req_headers["Content-Type"] = content_type
        return url, req_headers

    def ensure_bucket(self) -> None:
        url, headers = self._sigv4_headers("PUT", "", b"")
        with httpx.Client(timeout=self.timeout, trust_env=False) as client:
            resp = client.put(url, headers=headers, content=b"")
            if resp.status_code not in {200, 204, 409}:
                resp.raise_for_status()

    def put_bytes(self, data: bytes, ext: str = ".png") -> tuple[str, str, int]:
        sha = hashlib.sha256(data).hexdigest()
        clean_ext = ext if ext.startswith(".") else f".{ext}"
        key = f"blobs/{sha[:2]}/{sha}{clean_ext}"
        self.put_at_uri(key, data)
        return key, sha, len(data)

    def put_at_uri(self, key: str, data: bytes) -> None:
        url, headers = self._sigv4_headers("PUT", key, data)
        with httpx.Client(timeout=self.timeout, trust_env=False) as client:
            resp = client.put(url, headers=headers, content=data)
            if resp.status_code == 404:
                self.ensure_bucket()
                url, headers = self._sigv4_headers("PUT", key, data)
                resp = client.put(url, headers=headers, content=data)
            resp.raise_for_status()

    def read_bytes(self, uri: str) -> bytes | None:
        url, headers = self._sigv4_headers("GET", uri, b"")
        with httpx.Client(timeout=self.timeout, trust_env=False) as client:
            resp = client.get(url, headers=headers)
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp.content

    def delete_blob(self, uri: str) -> bool:
        url, headers = self._sigv4_headers("DELETE", uri, b"")
        with httpx.Client(timeout=self.timeout, trust_env=False) as client:
            resp = client.delete(url, headers=headers)
            return resp.status_code in {200, 204}

    def stats(self) -> tuple[int, int]:
        return (0, 0)

    async def ping(self) -> tuple[bool, str]:
        try:
            async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
                for path in ("/health", "/minio/health/live"):
                    resp = await client.get(f"{self.endpoint_url}{path}")
                    if resp.status_code < 500:
                        return True, f"HTTP {resp.status_code}"
                return False, f"HTTP {resp.status_code}"
        except Exception as exc:
            return False, str(exc)[:160]


# ==============================================================================
# 2. Pluggable Vector Engine Adapter (Qdrant REST v1 with Bi-Temporal Filters)
# ==============================================================================


# ==============================================================================
# 3. Pluggable Event & Cache Bus (In-Memory vs Redis for Background Streams)
# ==============================================================================


class EventCacheBus(ABC):
    """Pub/Sub + Stream replay buffer interface (In-Memory today, Redis for multi-worker)."""

    backend_name: str

    @abstractmethod
    async def publish_event(self, stream_id: str, event: dict[str, Any]) -> None:
        ...

    @abstractmethod
    async def finish_stream(self, stream_id: str) -> None:
        ...

    @abstractmethod
    async def subscribe(
        self, stream_id: str, *, from_index: int = 0
    ) -> AsyncIterator[dict[str, Any]]:
        ...

    @abstractmethod
    async def is_active(self, stream_id: str) -> bool:
        ...

    @abstractmethod
    async def snapshot(self, stream_id: str) -> dict[str, Any] | None:
        ...


class InMemoryEventBus(EventCacheBus):
    """Zero-dependency in-process event replay & fan-out bus powering background LLM streams."""

    backend_name = "memory"

    def __init__(self, max_retained_streams: int = 100) -> None:
        self._events: dict[str, list[dict[str, Any]]] = {}
        self._done: dict[str, bool] = {}
        self._conds: dict[str, asyncio.Condition] = {}
        self._max_retained = max_retained_streams

    def begin_stream(self, stream_id: str) -> None:
        # Evict oldest completed streams if exceeding retention limit
        if len(self._events) >= self._max_retained:
            for sid in list(self._events.keys()):
                if self._done.get(sid):
                    self._events.pop(sid, None)
                    self._done.pop(sid, None)
                    self._conds.pop(sid, None)
                    if len(self._events) < self._max_retained:
                        break
        self._events[stream_id] = []
        self._done[stream_id] = False
        self._conds[stream_id] = asyncio.Condition()

    async def publish_event(self, stream_id: str, event: dict[str, Any]) -> None:
        if stream_id not in self._events:
            self.begin_stream(stream_id)
        cond = self._conds[stream_id]
        async with cond:
            self._events[stream_id].append(event)
            cond.notify_all()

    async def finish_stream(self, stream_id: str) -> None:
        if stream_id not in self._conds:
            return
        cond = self._conds[stream_id]
        async with cond:
            self._done[stream_id] = True
            cond.notify_all()

    async def subscribe(
        self, stream_id: str, *, from_index: int = 0
    ) -> AsyncIterator[dict[str, Any]]:
        if stream_id not in self._conds:
            return
        cond = self._conds[stream_id]
        idx = from_index
        while True:
            async with cond:
                while idx >= len(self._events.get(stream_id, [])) and not self._done.get(
                    stream_id, True
                ):
                    await cond.wait()
                batch = list(self._events.get(stream_id, [])[idx:])
                done = self._done.get(stream_id, True)
            for ev in batch:
                idx += 1
                yield ev
            if done and idx >= len(self._events.get(stream_id, [])):
                break

    async def is_active(self, stream_id: str) -> bool:
        return stream_id in self._done and not self._done[stream_id]

    async def snapshot(self, stream_id: str) -> dict[str, Any] | None:
        if stream_id not in self._events:
            return None
        return {
            "stream_id": stream_id,
            "active": not self._done.get(stream_id, True),
            "event_count": len(self._events[stream_id]),
            "events": list(self._events[stream_id]),
        }


class RedisEventBus(InMemoryEventBus):
    """Redis-backed event bus adapter (uses redis.asyncio when installed, graceful fallback)."""

    backend_name = "redis"

    def __init__(self, redis_url: str, prefix: str = "stacksprout:") -> None:
        super().__init__()
        self.redis_url = redis_url
        self.prefix = prefix
        self._redis: Any = None

    async def _client(self) -> Any:
        if self._redis is not None:
            return self._redis
        import redis.asyncio as aioredis  # type: ignore[import-not-found]

        self._redis = aioredis.from_url(self.redis_url, decode_responses=True)
        return self._redis

    async def publish_event(self, stream_id: str, event: dict[str, Any]) -> None:
        await super().publish_event(stream_id, event)
        try:
            r = await self._client()
            key = f"{self.prefix}stream:{stream_id}"
            await r.rpush(key, json.dumps(event, ensure_ascii=False))
            await r.expire(key, 3600)
        except Exception:
            # Keep local replay buffer working even if Redis is temporarily unreachable
            return

    async def read_redis_events(self, stream_id: str) -> list[dict[str, Any]]:
        r = await self._client()
        key = f"{self.prefix}stream:{stream_id}"
        raw_items = await r.lrange(key, 0, -1)
        return [json.loads(x) for x in raw_items]

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None

    async def ping(self) -> tuple[bool, str]:
        try:
            r = await self._client()
            pong = await r.ping()
            return bool(pong), "PONG" if pong else "No response"
        except Exception as exc:
            return False, str(exc)[:160]
