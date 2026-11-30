"""Outbound email. "console" (default for development) logs the message and writes it to
var/outbox/ so password-reset links can be followed locally. "smtp" sends through any
standard SMTP server configured via environment variables (no paid service required)."""

from __future__ import annotations

import logging
import smtplib
import ssl
from datetime import UTC, datetime
from email.message import EmailMessage

from app.core.config import get_settings

log = logging.getLogger("aeai.email")


def send_email(to: str, subject: str, body: str) -> None:
    settings = get_settings()
    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)

    if settings.email_backend == "smtp":
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
            if settings.smtp_starttls:
                smtp.starttls(context=ssl.create_default_context())
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(msg)
        return

    if settings.is_production:
        log.error("Email backend is 'console' in production; message to %s not delivered", to)
        return
    settings.outbox_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    path = settings.outbox_dir / f"{stamp}.eml"
    path.write_text(msg.as_string())
    log.warning("DEV EMAIL to %s, subject %r, saved to %s\n%s", to, subject, path, body)
