"""Email delivery for OTP codes, with an SMTP backend and a console backend for local dev.

Sending is blocking. Call it from sync (def) route handlers, which FastAPI runs in a
thread pool, never directly from an async handler.
"""

import logging
import smtplib
import ssl
from email.message import EmailMessage
from typing import Protocol

from app.settings import Settings, get_settings

logger = logging.getLogger(__name__)

SMTP_TIMEOUT_SECONDS = 15

OTP_SUBJECT = "رمز التحقق - أدرِج"
OTP_BODY = "رمز التحقق الخاص بك هو: {code} — صالح لمدة {minutes} دقائق. إذا لم تطلب هذا الرمز فتجاهل الرسالة."

RESET_SUBJECT = "إعادة تعيين كلمة المرور - أدرِج"
RESET_BODY = (
    "رمز إعادة تعيين كلمة المرور هو: {code} — صالح لمدة {minutes} دقائق. "
    "إذا لم تطلب ذلك فتجاهل الرسالة، وكلمة مرورك الحالية لم تتغير."
)


class EmailSendError(Exception):
    """The message could not be delivered to the mail server."""


class EmailBackend(Protocol):
    def send(self, to: str, subject: str, body: str) -> None: ...


class ConsoleEmailBackend:
    """Local development only: writes the message to the server log instead of sending it."""

    def send(self, to: str, subject: str, body: str) -> None:
        # WARNING level so it shows up under uvicorn's default logging.
        logger.warning("[console email] To: %s | Subject: %s | %s", to, subject, body)


class SmtpEmailBackend:
    """Sends over SMTP with STARTTLS (normally port 587)."""

    def __init__(self, settings: Settings):
        self.settings = settings

    def send(self, to: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["From"] = self.settings.smtp_from
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)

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
    """Sends the code with the wording for its challenge purpose ("reset" or register/login)."""
    subject, body = (RESET_SUBJECT, RESET_BODY) if purpose == "reset" else (OTP_SUBJECT, OTP_BODY)
    backend.send(to, subject, body.format(code=code, minutes=valid_minutes))
