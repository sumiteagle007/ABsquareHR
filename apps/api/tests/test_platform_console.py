"""Founder platform console gates that do not need a live tenant database."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from src.identity.models import Identity
from src.identity.schemas import WorkspaceSummary
from src.identity.service import match_workspace_identifier
from src.main import app
from src.platform.console import founder_email, is_founder_identity
from src.platform.service import retired_workspace_slug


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


def test_employee_login_requires_workspace_identifier() -> None:
    client = TestClient(app)
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "employee@acmeindia.in", "password": "ABsquareUAT#2026"},
    )
    assert response.status_code == 422


def test_workspace_identifier_matches_slug_name_or_id() -> None:
    tenant_id = uuid.UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
    workspace = WorkspaceSummary(
        tenant_id=tenant_id,
        tenant_slug="acme-india",
        tenant_name="Acme Technologies India Pvt Ltd",
        membership_id=uuid.UUID("bbbbbbbb-cccc-dddd-eeee-ffffffffffff"),
        role_codes=["employee"],
        requires_mfa=False,
    )
    assert match_workspace_identifier([workspace], "acme-india") is workspace
    assert match_workspace_identifier([workspace], "Acme Technologies India Pvt Ltd") is workspace
    assert match_workspace_identifier([workspace], str(tenant_id)) is workspace
    assert match_workspace_identifier([workspace], "other-workspace") is None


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


def test_deleted_workspace_slug_is_rewritten_within_column_limit() -> None:
    tenant_id = uuid.UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
    rewritten = retired_workspace_slug("browser-console", tenant_id)
    assert rewritten == "browser-console-deleted-aaaaaaaabbbbccccddddeeeeeeeeeeee"
    assert rewritten != "browser-console"
    long_slug = "a" * 100
    truncated = retired_workspace_slug(long_slug, tenant_id)
    assert len(truncated) == 100
    assert truncated.endswith("-deleted-aaaaaaaabbbbccccddddeeeeeeeeeeee")
