"""Password strength rules for account creation, reset, and provisioning."""

from __future__ import annotations

import re

from src.core.exceptions import ValidationError

_UPPER = re.compile(r"[A-Z]")
_LOWER = re.compile(r"[a-z]")
_DIGIT = re.compile(r"\d")
_SPECIAL = re.compile(r"[^A-Za-z0-9]")


def validate_password_strength(password: str) -> str:
    """Require length and character-class diversity for newly set passwords."""
    if len(password) < 10 or len(password) > 128:
        raise ValidationError(
            "Password must be between 10 and 128 characters.",
            code="PASSWORD_POLICY",
        )
    if not _UPPER.search(password) or not _LOWER.search(password):
        raise ValidationError(
            "Password must include upper and lower case letters.",
            code="PASSWORD_POLICY",
        )
    if not _DIGIT.search(password) or not _SPECIAL.search(password):
        raise ValidationError(
            "Password must include a number and a special character.",
            code="PASSWORD_POLICY",
        )
    return password
