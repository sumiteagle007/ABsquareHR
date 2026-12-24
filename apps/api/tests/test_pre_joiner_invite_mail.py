"""Pre-joiner invite mail uses the local outbox when SES is not enabled."""

from __future__ import annotations

import json
from pathlib import Path

from src.core.config import settings
from src.notifications.mailer import send_transactional_email


def test_local_mailer_writes_invite_to_outbox(tmp_path: Path, monkeypatch) -> None:
    outbox = tmp_path / "outbox.jsonl"
    monkeypatch.setattr(settings, "email_transport", "log")
    monkeypatch.setattr(settings, "mail_outbox_path", str(outbox))

    result = send_transactional_email(
        to_email="candidate@example.com",
        subject="Complete your ABsquareHR joining KYC",
        text_body="Open https://example.test/join/demo",
        html_body="<p>Open the KYC form</p>",
    )

    assert result.status == "logged"
    rows = [json.loads(line) for line in outbox.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["to"] == "candidate@example.com"
    assert "join/demo" in rows[0]["text_body"]
