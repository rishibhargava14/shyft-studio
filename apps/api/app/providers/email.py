"""Email delivery (weekly digest, lead forwarding). Without SMTP_HOST, emails are logged instead of sent."""

from __future__ import annotations

import asyncio
import logging
import smtplib
from email.message import EmailMessage

from app.config import get_settings

log = logging.getLogger("dukaan.email")
OUTBOX: list[dict[str, str]] = []  # last emails, for the demo + tests


def _send_sync(to: str, subject: str, body: str) -> None:
    s = get_settings()
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = s.smtp_from, to, subject
    msg.set_content(body)
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as smtp:
        smtp.starttls()
        if s.smtp_user:
            smtp.login(s.smtp_user, s.smtp_password)
        smtp.send_message(msg)


async def send_email(to: str | None, subject: str, body: str) -> bool:
    if not to:
        return False
    OUTBOX.append({"to": to, "subject": subject, "body": body})
    del OUTBOX[:-50]
    if not get_settings().smtp_host:
        log.info("email (not sent, SMTP not configured) to=%s subject=%s", to, subject)
        return False
    await asyncio.to_thread(_send_sync, to, subject, body)
    return True
