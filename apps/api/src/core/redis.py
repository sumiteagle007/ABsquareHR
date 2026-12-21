"""Redis client and sub-second auth_version / refresh-token revocation store."""

from __future__ import annotations

import uuid
from typing import Any, Protocol

import redis.asyncio as aioredis

from src.core.config import settings


class AsyncRedisLike(Protocol):
    """Minimal async Redis protocol satisfied by redis.asyncio.Redis and fakeredis."""

    def get(self, name: str) -> Any: ...
    def set(self, name: str, value: str | int, ex: int | None = None) -> Any: ...
    def delete(self, *names: str) -> Any: ...


class AuthVersionStore:
    """Manages sub-second JWT revocation via per-membership auth_version & refresh JTIs."""

    def __init__(self, client: AsyncRedisLike) -> None:
        self._client = client

    @staticmethod
    def _av_key(tenant_id: uuid.UUID, identity_id: uuid.UUID) -> str:
        return f"auth_ver:{tenant_id}:{identity_id}"

    @staticmethod
    def _refresh_key(jti: str) -> str:
        return f"refresh_jti:{jti}"

    async def set_auth_version(
        self, tenant_id: uuid.UUID, identity_id: uuid.UUID, auth_version: int
    ) -> None:
        await self._client.set(self._av_key(tenant_id, identity_id), str(auth_version))

    async def get_auth_version(
        self, tenant_id: uuid.UUID, identity_id: uuid.UUID
    ) -> int | None:
        raw = await self._client.get(self._av_key(tenant_id, identity_id))
        if raw is None:
            return None
        return int(raw.decode("utf-8") if isinstance(raw, bytes) else raw)

    async def store_refresh_jti(
        self, jti: str, membership_id: uuid.UUID, ttl_seconds: int
    ) -> None:
        await self._client.set(self._refresh_key(jti), str(membership_id), ex=ttl_seconds)

    async def is_refresh_jti_active(self, jti: str) -> bool:
        return await self._client.get(self._refresh_key(jti)) is not None

    async def revoke_refresh_jti(self, jti: str) -> None:
        await self._client.delete(self._refresh_key(jti))


_redis_client: aioredis.Redis | None = None


def get_redis_client() -> aioredis.Redis:
    """Return singleton async Redis client."""
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(settings.redis_url, decode_responses=False)
    return _redis_client


def get_auth_store() -> AuthVersionStore:
    """FastAPI dependency returning AuthVersionStore."""
    return AuthVersionStore(get_redis_client())
