"""Email delivery for OTP codes, with an SMTP backend and a console backend for local dev.

EMAIL_BACKEND must be set explicitly ("smtp" emails the codes; "console" only writes them to the server log) and
is checked at start-up by check_email_settings(), with the SMTP settings it needs. A failed send raises
EmailSendError, which the auth routes answer with 502 email_send_failed: never a silent success.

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
# Port 465 is SMTP over SSL from the first byte (smtplib.SMTP_SSL); any other port (normally 587) uses STARTTLS.
SMTPS_PORT = 465
EMAIL_BACKENDS = ("smtp", "console")
# Settings the SMTP backend needs, by environment variable name. SMTP_PORT has a default (587).
REQUIRED_SMTP_SETTINGS = {
    "SMTP_HOST": "smtp_host",
    "SMTP_USER": "smtp_user",
    "SMTP_PASSWORD": "smtp_password",
    "SMTP_FROM": "smtp_from",
}


class EmailConfigError(RuntimeError):
    """EMAIL_BACKEND or an SMTP setting is missing or wrong. The message names variables, never their values."""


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
    """Sends over SMTP: SSL on port 465, STARTTLS on any other port (normally 587)."""

    def __init__(self, settings: Settings):
        self.settings = settings

    def _connect(self) -> smtplib.SMTP:
        host, port, context = self.settings.smtp_host, self.settings.smtp_port, ssl.create_default_context()
        if port == SMTPS_PORT:
            return smtplib.SMTP_SSL(host, port, timeout=SMTP_TIMEOUT_SECONDS, context=context)
        smtp = smtplib.SMTP(host, port, timeout=SMTP_TIMEOUT_SECONDS)
        try:
            smtp.starttls(context=context)
        except BaseException:
            smtp.close()
            raise
        return smtp

    def send(self, to: str, email: OutgoingEmail) -> None:
        message = build_message(self.settings.smtp_from, to, email)

        try:
            with self._connect() as smtp:
                smtp.login(self.settings.smtp_user, self.settings.smtp_password)
                smtp.send_message(message)
        except (smtplib.SMTPException, OSError) as exc:
            # The failure type and the server's reply code only: never the message body (it holds the code), the
            # recipient or the password.
            reply = getattr(exc, "smtp_code", None)
            hint = ""
            if isinstance(exc, smtplib.SMTPAuthenticationError):
                hint = " Check SMTP_USER and SMTP_PASSWORD (a Gmail account needs an App Password)."
            logger.error("SMTP send failed: %s%s.%s", type(exc).__name__, f" (reply {reply})" if reply else "", hint)
            raise EmailSendError from exc


def check_email_settings(settings: Settings | None = None) -> None:
    """Raise EmailConfigError unless EMAIL_BACKEND is "smtp" with every SMTP setting it needs, or "console".

    Called at server start-up, so a wrong setting stops the server with a clear message instead of codes that are
    silently not emailed. With "console" it warns that nothing will be emailed.
    """
    settings = settings or get_settings()
    choose = 'Set EMAIL_BACKEND=smtp in backend/.env to email the codes (or "console" for local development only: ' \
             "codes are written to the server log and nothing is emailed)."
    if not settings.email_backend:
        raise EmailConfigError(f"EMAIL_BACKEND is not set. {choose}")
    if settings.email_backend not in EMAIL_BACKENDS:
        raise EmailConfigError(f"Unknown EMAIL_BACKEND {settings.email_backend!r}. {choose}")
    if settings.email_backend == "console":
        logger.warning("EMAIL_BACKEND=console: verification codes are NOT emailed, only written to this log.")
        return
    missing = [name for name, field in REQUIRED_SMTP_SETTINGS.items() if not getattr(settings, field).strip()]
    if missing:
        raise EmailConfigError(f"EMAIL_BACKEND=smtp but these settings are empty in backend/.env: {', '.join(missing)}.")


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
