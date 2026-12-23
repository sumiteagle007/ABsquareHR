"""Pydantic request and response schemas for authentication, MFA, and RBAC."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    tenant_slug: str | None = None


class WorkspaceSummary(BaseModel):
    tenant_id: uuid.UUID
    tenant_slug: str
    tenant_name: str
    membership_id: uuid.UUID
    role_codes: list[str]
    requires_mfa: bool


class AuthTokenResponse(BaseModel):
    status: str  # "authenticated" | "mfa_required" | "mfa_enrollment_required" | "select_workspace"
    access_token: str | None = None
    token_type: str = "bearer"  # noqa: S105
    expires_in_seconds: int = 900
    mfa_challenge_token: str | None = None
    workspaces: list[WorkspaceSummary] = []


class SwitchTenantRequest(BaseModel):
    tenant_id: uuid.UUID


class MfaVerifyRequest(BaseModel):
    mfa_challenge_token: str
    code: str = Field(min_length=6, max_length=8)


class MfaSetupResponse(BaseModel):
    secret: str
    otpauth_uri: str


class MfaSetupRequest(BaseModel):
    current_code: str | None = Field(default=None, min_length=6, max_length=8)


class MfaConfirmSetupRequest(BaseModel):
    code: str = Field(min_length=6, max_length=8)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    status: str = "reset_dispatched"
    message: str
    expires_in_seconds: int = 900
    debug_reset_token: str | None = None


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    reset_token: str = Field(min_length=6, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class SetupChecklistItem(BaseModel):
    id: str
    title: str
    completed: bool
    phase: str


class AuthMeResponse(BaseModel):
    identity_id: uuid.UUID
    email: str
    full_name: str
    mfa_enabled: bool
    tenant_id: uuid.UUID
    tenant_slug: str
    tenant_name: str
    multi_entity_enabled: bool
    membership_id: uuid.UUID
    employee_id: uuid.UUID | None = None
    role_codes: list[str]
    permissions: list[str]
    sensitive_flags: list[str]
    workspaces: list[WorkspaceSummary]
    setup_checklist: list[SetupChecklistItem]
    server_time_utc: datetime
