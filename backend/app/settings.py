"""Settings for auth email delivery, loaded from backend/.env.

Only the auth/OTP code reads these. The rest of the app keeps its own config.
Secret values are excluded from repr so they never end up in logs.
"""

import logging
import os
import secrets
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Settings:
    email_backend: str
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str = field(repr=False)
    smtp_from: str
    # Key for hashing OTP codes (HMAC-SHA256).
    otp_secret: bytes = field(repr=False)


@lru_cache
def get_settings() -> Settings:
    # Real environment variables win over values in .env.
    load_dotenv(ENV_PATH)

    # No default: an unset EMAIL_BACKEND used to fall back to "console" silently, so codes were only printed to the
    # log while the API said they were sent. app.services.email_sender.check_email_settings() now stops the server
    # at start-up until it is set to "smtp" or "console".
    email_backend = os.getenv("EMAIL_BACKEND", "").strip().lower()

    otp_secret = os.getenv("OTP_SECRET", "")
    if not otp_secret:
        # Works for local dev; pending codes stop verifying after a server restart.
        logger.warning("OTP_SECRET is not set; using a random secret for this process.")
        otp_secret = secrets.token_hex(32)

    return Settings(
        email_backend=email_backend,
        smtp_host=os.getenv("SMTP_HOST", ""),
        smtp_port=int(os.getenv("SMTP_PORT") or 587),
        smtp_user=os.getenv("SMTP_USER", ""),
        smtp_password=os.getenv("SMTP_PASSWORD", ""),
        smtp_from=os.getenv("SMTP_FROM", ""),
        otp_secret=otp_secret.encode(),
    )
