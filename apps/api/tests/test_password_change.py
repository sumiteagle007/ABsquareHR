"""Password change and reset gates that do not need a live tenant database."""

from __future__ import annotations

from fastapi.testclient import TestClient

from src.main import app


def test_employee_change_password_requires_session() -> None:
    client = TestClient(app)
    response = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "OldPassword#1", "new_password": "NewPassword#2"},
    )
    assert response.status_code == 401


def test_platform_change_password_requires_founder_session() -> None:
    client = TestClient(app)
    response = client.post(
        "/api/v1/platform/auth/change-password",
        json={"current_password": "OldPassword#1", "new_password": "NewPassword#2"},
    )
    assert response.status_code == 401


def test_platform_forgot_password_rejects_empty_body() -> None:
    client = TestClient(app)
    response = client.post("/api/v1/platform/auth/forgot-password", json={})
    assert response.status_code == 422


def test_platform_reset_password_rejects_empty_body() -> None:
    client = TestClient(app)
    response = client.post("/api/v1/platform/auth/reset-password", json={})
    assert response.status_code == 422


def test_public_signup_still_requires_founder_session() -> None:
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
