"""Tests for email delivery settings and the SMTP backend (run from backend/: python -m pytest).

No real email is sent: smtplib is replaced by fakes.
"""

import asyncio
import logging
import smtplib
from dataclasses import replace
from datetime import timedelta

import pytest

from app.auth_models import OtpChallenge
from app.main import app, lifespan
from app.models import utc_now
from app.services import email_sender
from app.services.email_sender import (
    EmailConfigError,
    EmailSendError,
    SmtpEmailBackend,
    check_email_settings,
    get_email_backend,
)
from app.services.email_templates import render_otp_email
from app.settings import Settings, get_settings
from tests.test_auth_otp import (
    COMPANY,
    EMAIL,
    PASSWORD,
    error_code,
    register,
    registered_and_verified,
    shift_challenge,
)

SMTP_PASSWORD = "app-password-SECRET"
SMTP = Settings(
    email_backend="smtp",
    smtp_host="smtp.example.com",
    smtp_port=587,
    smtp_user="sender@example.com",
    smtp_password=SMTP_PASSWORD,
    smtp_from="Adrej <sender@example.com>",
    otp_secret=b"test",
)


class FakeSMTP:
    """Records what the backend does instead of talking to a server. `fail_on` makes one step raise."""

    calls: list = []
    fail_on: dict = {}

    def __init__(self, host, port, timeout=None, context=None):
        self.calls.append((type(self).__name__, host, port))
        if "connect" in self.fail_on:
            raise self.fail_on["connect"]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.calls.append("quit")

    def close(self):
        self.calls.append("close")

    def starttls(self, context=None):
        self.calls.append("starttls")

    def login(self, user, password):
        self.calls.append(("login", user))
        if "login" in self.fail_on:
            raise self.fail_on["login"]

    def send_message(self, message):
        self.calls.append(("send", message["To"]))


class FakeSMTP_SSL(FakeSMTP):  # noqa: N801  (mirrors smtplib.SMTP_SSL)
    pass


@pytest.fixture
def fake_smtp(monkeypatch):
    FakeSMTP.calls = []
    FakeSMTP.fail_on = {}
    monkeypatch.setattr(email_sender.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(email_sender.smtplib, "SMTP_SSL", FakeSMTP_SSL)
    return FakeSMTP


AUTH_ERROR = smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted.")


# --- Start-up check -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("backend", ["", "  ", "mailgun"])
def test_missing_or_unknown_email_backend_is_refused(backend):
    with pytest.raises(EmailConfigError, match="EMAIL_BACKEND") as error:
        check_email_settings(replace(SMTP, email_backend=backend.strip().lower()))
    assert "EMAIL_BACKEND=smtp" in str(error.value)


def test_smtp_with_missing_settings_names_them_without_values():
    with pytest.raises(EmailConfigError) as error:
        check_email_settings(replace(SMTP, smtp_password="", smtp_from=" "))
    message = str(error.value)
    assert "SMTP_PASSWORD" in message and "SMTP_FROM" in message
    assert "SMTP_HOST" not in message and "smtp.example.com" not in message and "sender@example.com" not in message


def test_complete_smtp_settings_pass_and_console_warns(caplog):
    check_email_settings(SMTP)
    with caplog.at_level(logging.WARNING, logger="app.services.email_sender"):
        check_email_settings(replace(SMTP, email_backend="console"))
    assert "NOT emailed" in caplog.text


def test_server_refuses_to_start_without_email_backend(monkeypatch):
    monkeypatch.setenv("EMAIL_BACKEND", "")  # an empty variable is not overridden by backend/.env
    get_settings.cache_clear()
    try:
        with pytest.raises(SystemExit, match="EMAIL_BACKEND is not set"):
            asyncio.run(lifespan(app).__aenter__())  # stops before adrej.db is opened
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


# --- The SMTP backend -----------------------------------------------------------------------------------------

def test_port_587_uses_starttls(fake_smtp):
    SmtpEmailBackend(SMTP).send(EMAIL, render_otp_email("123456", 10, "login"))
    assert fake_smtp.calls == [("FakeSMTP", "smtp.example.com", 587), "starttls", ("login", "sender@example.com"),
                               ("send", EMAIL), "quit"]


def test_port_465_uses_ssl_without_starttls(fake_smtp):
    SmtpEmailBackend(replace(SMTP, smtp_port=465)).send(EMAIL, render_otp_email("123456", 10, "login"))
    assert fake_smtp.calls == [("FakeSMTP_SSL", "smtp.example.com", 465), ("login", "sender@example.com"),
                               ("send", EMAIL), "quit"]


@pytest.mark.parametrize("step, error", [
    ("login", AUTH_ERROR),
    ("connect", ConnectionRefusedError("refused")),
    ("connect", TimeoutError("timed out")),
])
def test_a_failed_send_raises_and_logs_no_secret(fake_smtp, caplog, step, error):
    fake_smtp.fail_on = {step: error}
    with caplog.at_level(logging.ERROR, logger="app.services.email_sender"):
        with pytest.raises(EmailSendError):
            SmtpEmailBackend(SMTP).send(EMAIL, render_otp_email("654321", 10, "login"))
    assert type(error).__name__ in caplog.text
    for secret in (SMTP_PASSWORD, "654321", EMAIL):
        assert secret not in caplog.text
    if step == "login":
        assert "(reply 535)" in caplog.text and "App Password" in caplog.text


# --- Every route that sends a code answers a failed send with 502 email_send_failed ---------------------------

def test_every_route_reports_a_failed_smtp_send(client, inbox, db_factory, fake_smtp):
    registered_and_verified(client, inbox)  # with the console backend
    pending = register(client, email="pending@example.com")["challenge_id"]
    shift_challenge(db_factory, pending, last_sent_at=utc_now() - timedelta(minutes=2))  # past the resend cooldown

    fake_smtp.fail_on = {"login": AUTH_ERROR}
    app.dependency_overrides[get_email_backend] = lambda: SmtpEmailBackend(SMTP)
    responses = {
        "resend-otp": client.post("/auth/resend-otp", json={"challenge_id": pending}),
        "register": client.post("/auth/register",
                                json={"email": "new@example.com", "password": PASSWORD, "company_name": COMPANY}),
        "login": client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD}),
        "forgot-password": client.post("/auth/forgot-password", json={"email": EMAIL}),
    }
    for name, response in responses.items():
        assert response.status_code == 502, name
        assert error_code(response) == "email_send_failed", name
        assert response.json()["detail"]["message"] == "The verification email could not be sent. Try again."
        assert SMTP_PASSWORD not in response.text
    # A code that never arrived must not be usable: the failed challenges are removed.
    with db_factory() as db:
        assert db.get(OtpChallenge, pending) is None
