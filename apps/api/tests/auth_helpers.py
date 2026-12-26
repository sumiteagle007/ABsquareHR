"""Shared login helper for live API tests, including demo MFA completion."""

from __future__ import annotations

import os

import httpx
import pyotp

DEMO_PASSWORD = os.environ.get("UAT_DEMO_CREDENTIAL", "ABsquareUAT#2026")
DEMO_MFA_SECRET = os.environ.get("UAT_DEMO_MFA_SECRET", "JBSWY3DPEHPK3PXP")
TENANT_SLUG = "acme-india"
_ENROLLED_SECRETS: dict[str, str] = {}


def login(client: httpx.Client, email: str, *, tenant_slug: str = TENANT_SLUG) -> str:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": DEMO_PASSWORD, "tenant_slug": tenant_slug},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    mfa_secret = _ENROLLED_SECRETS.get(email, DEMO_MFA_SECRET)
    if body.get("status") == "mfa_enrollment_required":
        setup = client.post(
            "/api/v1/auth/mfa/setup",
            json={"mfa_challenge_token": body["mfa_challenge_token"]},
        )
        assert setup.status_code == 200, setup.text
        mfa_secret = setup.json()["secret"]
        confirmed = client.post(
            "/api/v1/auth/mfa/confirm",
            json={
                "mfa_challenge_token": body["mfa_challenge_token"],
                "code": pyotp.TOTP(mfa_secret).now(),
            },
        )
        assert confirmed.status_code == 200, confirmed.text
        _ENROLLED_SECRETS[email] = mfa_secret
        response = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": DEMO_PASSWORD, "tenant_slug": tenant_slug},
        )
        assert response.status_code == 200, response.text
        body = response.json()
    if body.get("status") == "mfa_required":
        verified = client.post(
            "/api/v1/auth/mfa/verify",
            json={
                "mfa_challenge_token": body["mfa_challenge_token"],
                "code": pyotp.TOTP(mfa_secret).now(),
            },
        )
        assert verified.status_code == 200, verified.text
        body = verified.json()
    assert body["status"] == "authenticated", body
    token = body["access_token"]
    assert token
    return str(token)
