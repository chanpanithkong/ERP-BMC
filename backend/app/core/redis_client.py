import asyncio
from datetime import datetime, timedelta, timezone
from typing import Optional
import redis.asyncio as aioredis

from app.core.config import get_settings


class InMemoryCacheFallback:
    """Fallback cache/rate-limiter when Redis is not reachable in local test/dev."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, Optional[datetime]]] = {}
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> Optional[str]:
        async with self._lock:
            item = self._store.get(key)
            if not item:
                return None
            val, exp = item
            if exp and datetime.now(timezone.utc) >= exp:
                del self._store[key]
                return None
            return val

    async def set(self, key: str, value: str, ex: Optional[int] = None) -> None:
        async with self._lock:
            exp = datetime.now(timezone.utc) + timedelta(seconds=ex) if ex else None
            self._store[key] = (value, exp)

    async def delete(self, *keys: str) -> None:
        async with self._lock:
            for k in keys:
                self._store.pop(k, None)

    async def incr(self, key: str) -> int:
        async with self._lock:
            item = self._store.get(key)
            val = 0
            exp = None
            if item:
                raw, exp = item
                if exp and datetime.now(timezone.utc) >= exp:
                    val = 0
                    exp = None
                else:
                    val = int(raw)
            val += 1
            self._store[key] = (str(val), exp)
            return val

    async def expire(self, key: str, seconds: int) -> None:
        async with self._lock:
            item = self._store.get(key)
            if item:
                val, _ = item
                self._store[key] = (val, datetime.now(timezone.utc) + timedelta(seconds=seconds))

    async def keys(self, pattern: str) -> list[str]:
        prefix = pattern.rstrip("*")
        async with self._lock:
            return [k for k in self._store if k.startswith(prefix)]

    async def ping(self) -> bool:
        return True


class RedisManager:
    def __init__(self) -> None:
        self._client: Optional[aioredis.Redis] = None
        self._fallback = InMemoryCacheFallback()
        self._use_fallback = False

    async def get_client(self):
        if self._use_fallback:
            return self._fallback
        if self._client is None:
            settings = get_settings()
            try:
                client = aioredis.from_url(settings.REDIS_URL, decode_responses=True, socket_connect_timeout=1.5)
                await client.ping()
                self._client = client
            except Exception:
                self._use_fallback = True
                return self._fallback
        try:
            await self._client.ping()
            return self._client
        except Exception:
            self._use_fallback = True
            return self._fallback

    async def is_redis_live(self) -> bool:
        client = await self.get_client()
        return not isinstance(client, InMemoryCacheFallback)

    async def delete_pattern(self, pattern: str) -> None:
        client = await self.get_client()
        if isinstance(client, InMemoryCacheFallback):
            matched = await client.keys(pattern)
            if matched:
                await client.delete(*matched)
        else:
            keys = [k async for k in client.scan_iter(match=pattern)]
            if keys:
                await client.delete(*keys)

    async def check_rate_limit(self, key: str, limit: int = 10, window_sec: int = 60) -> tuple[bool, int]:
        """Fixed-window counter via Redis with automatic in-memory fallback."""
        client = await self.get_client()
        count = int(await client.incr(key))
        if count == 1:
            await client.expire(key, window_sec)
        return count <= limit, count


redis_manager = RedisManager()
