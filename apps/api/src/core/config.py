"""Application configuration loaded from environment variables."""

from __future__ import annotations

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_ENVIRONMENTS: frozenset[str] = frozenset({"development", "dev", "test", "local"})
_DEV_JWT_DEFAULT = "dev-only-change-me-in-production-32bytes-minimum"
_DEV_ENC_DEFAULT = "dev-only-fernet-or-32byte-base64-key-change-me"
_UNSAFE_SECRET_MARKERS = ("dev-only-", "uat-change-me-", "change-me-")


class Settings(BaseSettings):
    """Typed runtime settings for ABsquareHR FastAPI service."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "ABsquareHR API"
    api_v1_prefix: str = "/api/v1"

    database_url: str = (
        "postgresql+asyncpg://absquarehr_app:absquarehr_app_dev_secret@localhost:6434/absquarehr"
    )
    migration_database_url: str = (
        "postgresql+asyncpg://absquarehr_migrator:absquarehr_migrator_dev_secret@localhost:5434/absquarehr"
    )

    redis_url: str = "redis://localhost:6380/0"
    celery_broker_url: str = "redis://localhost:6380/1"

    jwt_secret_key: str = Field(
        default=_DEV_JWT_DEFAULT,
        min_length=32,
    )
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 7

    # Base64-encoded 32-byte key or deterministic dev key
    envelope_encryption_key: str = Field(
        default=_DEV_ENC_DEFAULT,
        min_length=32,
    )
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ]
    cookie_secure: bool | None = None

    email_transport: str = "log"
    ses_from_email: str = ""
    ses_region: str = "ap-south-1"
    public_app_url: str = "http://127.0.0.1:43127"
    mail_outbox_path: str = ""

    s3_upload_bucket: str = ""
    s3_region: str = ""
    selfie_storage_dir: str = "var/absquarehr-selfies"
    dpdp_notice_version: str = "2026-12-01"

    # Only this identity may open the platform console. Password is used once
    # to create the founder account when it does not already exist.
    platform_founder_email: str = "sumit.chowdhary@spekkatech.com"
    platform_founder_password: str = ""

    @property
    def use_secure_cookies(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.app_env.strip().lower() != "development"

    @model_validator(mode="after")
    def _reject_dev_secrets_outside_dev(self) -> Settings:
        """BUG-101: Fail closed at startup if staging/prod attempts to boot with dev defaults."""
        env_norm = self.app_env.strip().lower()
        if env_norm not in _DEV_ENVIRONMENTS:
            jwt_norm = self.jwt_secret_key.strip().lower()
            enc_norm = self.envelope_encryption_key.strip().lower()
            if any(marker in jwt_norm for marker in _UNSAFE_SECRET_MARKERS):
                raise ValueError(
                    f"Refusing to start in APP_ENV='{self.app_env}' with a placeholder JWT_SECRET_KEY."
                )
            if any(marker in enc_norm for marker in _UNSAFE_SECRET_MARKERS):
                raise ValueError(
                    f"Refusing to start in APP_ENV='{self.app_env}' with a placeholder ENVELOPE_ENCRYPTION_KEY."
                )
            if env_norm in {"production", "prod", "uat"} and (
                "absquarehr_app_dev_secret" in self.database_url
                or "absquarehr_migrator_dev_secret" in self.migration_database_url
            ):
                raise ValueError(
                    f"Refusing to start in APP_ENV='{self.app_env}' with default database passwords."
                )
        return self


settings = Settings()
