"""Unit coverage for security-audit remediations that do not need a live tenant."""

from __future__ import annotations

import pytest

from src.core.csv_safe import neutralize_csv_cell
from src.core.exceptions import ForbiddenError, ValidationError
from src.core.passwords import validate_password_strength
from src.identity.rbac import DEFAULT_ROLE_TEMPLATES, assert_can_assign_workspace_roles


def test_invalid_signup_returns_422_without_database() -> None:
    from fastapi.testclient import TestClient

    from src.main import app

    client = TestClient(app)
    response = client.post("/api/v1/platform/signup", json={})
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_hr_head_requires_mfa() -> None:
    hr_head = next(template for template in DEFAULT_ROLE_TEMPLATES if template.code == "hr_head")
    assert hr_head.requires_mfa is True


def test_password_policy_rejects_short_or_simple_secrets() -> None:
    with pytest.raises(ValidationError):
        validate_password_strength("short")
    with pytest.raises(ValidationError):
        validate_password_strength("alllowercase1!")
    assert validate_password_strength("ABsquareUAT#2026") == "ABsquareUAT#2026"


def test_csv_formula_prefixes_are_neutralized() -> None:
    assert neutralize_csv_cell("=CMD()") == "'=CMD()"
    assert neutralize_csv_cell("+1+1") == "'+1+1"
    assert neutralize_csv_cell("Priya") == "Priya"


def test_system_role_assignment_requires_held_permissions() -> None:
    hr_head = next(template for template in DEFAULT_ROLE_TEMPLATES if template.code == "hr_head")
    manager = next(
        template for template in DEFAULT_ROLE_TEMPLATES if template.code == "reporting_manager"
    )
    with pytest.raises(ForbiddenError) as exc:
        assert_can_assign_workspace_roles(
            actor_role_codes={"hr_head"},
            actor_permissions=set(hr_head.permissions),
            target_role_code="reporting_manager",
            target_permissions=set(manager.permissions),
            target_is_system_template=True,
        )
    assert exc.value.code == "PRIVILEGE_ESCALATION_BLOCKED"
