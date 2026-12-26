"""Founder platform-console authentication dependency."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.core.exceptions import UnauthorizedError
from src.core.redis import AuthVersionStore, get_auth_store
from src.core.security import decode_token
from src.platform.console import PLATFORM_SCOPE_ID

_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class PlatformAdminContext:
    identity_id: uuid.UUID
    auth_version: int


async def get_platform_admin_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    auth_store: AuthVersionStore = Depends(get_auth_store),
) -> PlatformAdminContext:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Missing authentication credentials.")
    payload = decode_token(credentials.credentials, expected_type="platform_access")
    identity_id = uuid.UUID(str(payload["sub"]))
    auth_version = int(payload["av"])
    try:
        current_av = await auth_store.get_auth_version(PLATFORM_SCOPE_ID, identity_id)
    except Exception as exc:
        raise UnauthorizedError(
            "Session verification is temporarily unavailable. Please sign in again.",
            code="SESSION_STORE_UNAVAILABLE",
        ) from exc
    if current_av is None or current_av != auth_version:
        raise UnauthorizedError(
            "Your session permissions were updated or revoked. Please sign in again.",
            code="SESSION_REVOKED",
        )
    return PlatformAdminContext(identity_id=identity_id, auth_version=auth_version)
