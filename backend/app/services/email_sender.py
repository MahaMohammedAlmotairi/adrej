"""Email delivery for OTP codes, with an SMTP backend and a console backend for local dev.

Sending is blocking. Call it from sync (def) route handlers, which FastAPI runs in a
thread pool, never directly from an async handler.
"""

import logging
import smtplib
import ssl
from email.message import EmailMessage
from typing import Protocol

from app.services.email_templates import OutgoingEmail, render_otp_email
from app.settings import Settings, get_settings

logger = logging.getLogger(__name__)

SMTP_TIMEOUT_SECONDS = 15


class EmailSendError(Exception):
    """The message could not be delivered to the mail server."""


class EmailBackend(Protocol):
    def send(self, to: str, email: OutgoingEmail) -> None: ...


class ConsoleEmailBackend:
    """Local development only: writes the message to the server log instead of sending it.

    Only the plain-text part is logged; run scripts/preview_email.py to see the HTML.
    """

    def send(self, to: str, email: OutgoingEmail) -> None:
        text = " | ".join(line for line in email.text.splitlines() if line)
        # WARNING level so it shows up under uvicorn's default logging.
        logger.warning("[console email] To: %s | Subject: %s | %s", to, email.subject, text)


def build_message(sender: str, to: str, email: OutgoingEmail) -> EmailMessage:
    """multipart/alternative: plain text first, HTML second (clients show the last part they support)."""
    message = EmailMessage()
    message["From"] = sender
    message["To"] = to
    message["Subject"] = email.subject
    message.set_content(email.text)
    message.add_alternative(email.html, subtype="html")
    return message


class SmtpEmailBackend:
    """Sends over SMTP with STARTTLS (normally port 587)."""

    def __init__(self, settings: Settings):
        self.settings = settings

    def send(self, to: str, email: OutgoingEmail) -> None:
        message = build_message(self.settings.smtp_from, to, email)

        try:
            with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=SMTP_TIMEOUT_SECONDS) as smtp:
                smtp.starttls(context=ssl.create_default_context())
                smtp.login(self.settings.smtp_user, self.settings.smtp_password)
                smtp.send_message(message)
        except (smtplib.SMTPException, OSError) as exc:
            # Log the failure type only: never the message body (it holds the code).
            logger.error("SMTP send failed: %s", type(exc).__name__)
            raise EmailSendError from exc


def get_email_backend() -> EmailBackend:
    """FastAPI dependency: the backend chosen by EMAIL_BACKEND ("smtp" or "console")."""
    settings = get_settings()
    if settings.email_backend == "smtp":
        return SmtpEmailBackend(settings)
    if settings.email_backend == "console":
        return ConsoleEmailBackend()
    raise RuntimeError(f"Unknown EMAIL_BACKEND: {settings.email_backend!r} (use 'smtp' or 'console').")


def send_otp_email(backend: EmailBackend, to: str, code: str, valid_minutes: int, purpose: str) -> None:
    """Sends the code with the wording for its challenge purpose ("register", "login" or "reset")."""
    backend.send(to, render_otp_email(code, valid_minutes, purpose))
