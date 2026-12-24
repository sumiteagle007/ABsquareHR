"""Transactional email delivery through Amazon SES, with a local outbox fallback."""

from __future__ import annotations

import json
import logging
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from src.core.config import settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class MailDeliveryResult:
    status: str
    error: str | None = None


def send_transactional_email(
    *,
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str,
) -> MailDeliveryResult:
    """Send one transactional email. Local environments write the message to an outbox."""
    transport = settings.email_transport.strip().lower()
    if transport == "ses":
        return _send_ses(to_email=to_email, subject=subject, text_body=text_body, html_body=html_body)
    _write_outbox(to_email=to_email, subject=subject, text_body=text_body)
    logger.info("Transactional email written to local outbox for %s", to_email)
    return MailDeliveryResult(status="logged")


def _send_ses(*, to_email: str, subject: str, text_body: str, html_body: str) -> MailDeliveryResult:
    from_email = settings.ses_from_email.strip()
    if not from_email:
        return MailDeliveryResult(status="failed", error="SES sender email is not configured.")
    try:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError

        client = boto3.client("ses", region_name=settings.ses_region)
        client.send_email(
            Source=from_email,
            Destination={"ToAddresses": [to_email]},
            Message={
                "Subject": {"Data": subject, "Charset": "UTF-8"},
                "Body": {
                    "Text": {"Data": text_body, "Charset": "UTF-8"},
                    "Html": {"Data": html_body, "Charset": "UTF-8"},
                },
            },
        )
    except (BotoCoreError, ClientError, OSError) as exc:
        logger.warning("SES delivery failed for %s: %s", to_email, exc.__class__.__name__)
        return MailDeliveryResult(status="failed", error=_safe_ses_error(exc))
    return MailDeliveryResult(status="sent")


def _safe_ses_error(exc: BaseException) -> str:
    response = getattr(exc, "response", None)
    if isinstance(response, dict):
        error = response.get("Error")
        if isinstance(error, dict):
            code = str(error.get("Code") or "SES_ERROR")
            message = str(error.get("Message") or "Amazon SES rejected the email.")
            return f"{code}: {message}"[:300]
    return "Amazon SES could not send the email."


def _write_outbox(*, to_email: str, subject: str, text_body: str) -> None:
    configured = settings.mail_outbox_path.strip()
    path = Path(configured) if configured else Path(tempfile.gettempdir()) / "absquarehr-mail-outbox.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "to": to_email,
        "subject": subject,
        "text_body": text_body,
        "created_at": datetime.now(UTC).isoformat(),
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")
