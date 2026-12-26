"""Client IP extraction that does not trust a caller-supplied forwarded hop."""

from __future__ import annotations

from fastapi import Request


def extract_client_ip(request: Request) -> str:
    """Return the proxy-normalized client address.

    Uvicorn is started with ``--proxy-headers`` and a restricted
    ``--forwarded-allow-ips`` list, so ``request.client.host`` is the address
    Caddy observed. Reading the first ``X-Forwarded-For`` hop would let a
    client rotate rate-limit keys.
    """
    if request.client and request.client.host:
        return request.client.host
    return "unknown"
