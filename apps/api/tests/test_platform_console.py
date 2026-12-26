"""Founder platform console gates that do not need a live tenant database."""

from __future__ import annotations

from fastapi.testclient import TestClient

from src.identity.models import Identity
from src.main import app
from src.platform.console import founder_email, is_founder_identity


def test_public_signup_requires_founder_session() -> None:
    client = TestClient(app)
    response = client.post(
        "/api/v1/platform/signup",
        json={
            "company_name": "Blocked Co",
            "company_slug": "blocked-co",
            "owner_name": "Owner Person",
            "owner_email": "owner@example.com",
            "password": "ABsquareUAT#2026",
            "plan_code": "growth",
        },
    )
    assert response.status_code == 401


def test_platform_console_requires_founder_session() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/platform/console/workspaces")
    assert response.status_code == 401


def test_platform_login_rejects_empty_body() -> None:
    client = TestClient(app)
    response = client.post("/api/v1/platform/auth/login", json={})
    assert response.status_code == 422


def test_only_configured_founder_email_is_treated_as_founder() -> None:
    founder = Identity(
        email=founder_email(),
        full_name="Founder",
        password_hash="hash",
        is_platform_admin=True,
        status="active",
    )
    other = Identity(
        email="someone@example.com",
        full_name="Other",
        password_hash="hash",
        is_platform_admin=True,
        status="active",
    )
    assert is_founder_identity(founder) is True
    assert is_founder_identity(other) is False
