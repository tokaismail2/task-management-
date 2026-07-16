"""Redis connection management and simple cache helpers."""
import json
from typing import Any, Optional

from redis.asyncio import Redis, from_url

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_redis_client: Optional[Redis] = None


async def get_redis() -> Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)
    return _redis_client


async def close_redis() -> None:
    global _redis_client
    if _redis_client is not None:
        await _redis_client.close()
        _redis_client = None


class CacheService:
    """Thin wrapper around Redis for JSON caching with TTL and prefix invalidation."""

    def __init__(self, redis: Redis):
        self._redis = redis

    async def get_json(self, key: str) -> Optional[Any]:
        try:
            raw = await self._redis.get(key)
            return json.loads(raw) if raw else None
        except Exception as exc:  # pragma: no cover - resilience
            logger.warning("cache_get_failed", key=key, error=str(exc))
            return None

    async def set_json(self, key: str, value: Any, ttl: int = settings.CACHE_TTL_SECONDS) -> None:
        try:
            await self._redis.set(key, json.dumps(value, default=str), ex=ttl)
        except Exception as exc:  # pragma: no cover - resilience
            logger.warning("cache_set_failed", key=key, error=str(exc))

    async def delete_prefix(self, prefix: str) -> None:
        try:
            async for key in self._redis.scan_iter(match=f"{prefix}*"):
                await self._redis.delete(key)
        except Exception as exc:  # pragma: no cover - resilience
            logger.warning("cache_invalidate_failed", prefix=prefix, error=str(exc))
