"""Email OTP challenges: creation, verification, and resending.

Codes come from `secrets`, are stored only as HMAC-SHA256 (keyed by OTP_SECRET and
bound to the challenge ID), and are compared in constant time.
"""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.auth_models import OtpChallenge, User
from app.models import utc_now
from app.settings import get_settings

CODE_DIGITS = 6
CODE_TTL = timedelta(minutes=10)
MAX_ATTEMPTS = 5
RESEND_COOLDOWN = timedelta(seconds=60)
MAX_SENDS = 5


class OtpError(Exception):
    """A rejected OTP operation. `code` is the machine-readable error code for the API."""

    def __init__(self, code: str, status_code: int, **extra):
        super().__init__(code)
        self.code = code
        self.status_code = status_code
        self.extra = extra


def generate_code() -> str:
    return f"{secrets.randbelow(10**CODE_DIGITS):0{CODE_DIGITS}d}"


def hash_code(challenge_id: str, code: str) -> str:
    key = get_settings().otp_secret
    return hmac.new(key, f"{challenge_id}:{code}".encode(), hashlib.sha256).hexdigest()


def resend_available_at(challenge: OtpChallenge) -> datetime:
    return challenge.last_sent_at + RESEND_COOLDOWN


def create_challenge(db: Session, user: User, purpose: str) -> tuple[OtpChallenge, str]:
    """Start a new challenge for `user`, replacing any open ones. Returns it with the plain code to send.

    The delete and the insert are in the caller's one transaction (committed together), so the user
    never has two open challenges. All purposes are deleted, not only `purpose`: a new login also
    ends a pending reset code, and the reverse.
    """
    db.execute(delete(OtpChallenge).where(OtpChallenge.user_id == user.id, OtpChallenge.consumed_at.is_(None)))
    now = utc_now()
    challenge_id = secrets.token_urlsafe(32)
    code = generate_code()
    challenge = OtpChallenge(
        id=challenge_id,
        user_id=user.id,
        purpose=purpose,
        code_hash=hash_code(challenge_id, code),
        attempts=0,
        send_count=1,
        last_sent_at=now,
        expires_at=now + CODE_TTL,
    )
    db.add(challenge)
    return challenge, code


def _get_open_challenge(db: Session, challenge_id: str, purposes: set[str] | None = None) -> OtpChallenge:
    challenge = db.get(OtpChallenge, challenge_id)
    if challenge is None or challenge.consumed_at is not None:
        raise OtpError("invalid_challenge", 404)
    # A challenge used on the wrong endpoint looks the same as an unknown one,
    # and doesn't spend an attempt.
    if purposes is not None and challenge.purpose not in purposes:
        raise OtpError("invalid_challenge", 404)
    if challenge.locked_at is not None:
        raise OtpError("too_many_attempts", 429)
    return challenge


def verify(db: Session, challenge_id: str, code: str, purposes: set[str]) -> OtpChallenge:
    """Consume the challenge if `code` matches and its purpose is one of `purposes`.

    Commits attempt counts; the caller commits success.
    """
    challenge = _get_open_challenge(db, challenge_id, purposes)
    now = utc_now()
    if now >= challenge.expires_at:
        raise OtpError("expired", 410)

    if not hmac.compare_digest(hash_code(challenge.id, code), challenge.code_hash):
        # Increment in SQL so concurrent wrong guesses can't share one attempt.
        attempts = db.execute(
            update(OtpChallenge)
            .where(OtpChallenge.id == challenge.id)
            .values(attempts=OtpChallenge.attempts + 1)
            .returning(OtpChallenge.attempts)
        ).scalar_one()
        if attempts >= MAX_ATTEMPTS:
            db.execute(update(OtpChallenge).where(OtpChallenge.id == challenge.id).values(locked_at=now))
            db.commit()
            raise OtpError("too_many_attempts", 429)
        db.commit()
        raise OtpError("invalid_code", 400, remaining_attempts=MAX_ATTEMPTS - attempts)

    # Single use: only one request can flip consumed_at from NULL. The WHERE also requires the
    # code hash that was just checked, so a code replaced by a resend in the meantime is refused.
    consumed = db.execute(
        update(OtpChallenge)
        .where(
            OtpChallenge.id == challenge.id,
            OtpChallenge.consumed_at.is_(None),
            OtpChallenge.code_hash == challenge.code_hash,
        )
        .values(consumed_at=now)
    ).rowcount
    if consumed != 1:
        db.refresh(challenge)
        if challenge.consumed_at is not None:
            raise OtpError("invalid_challenge", 404)
        # A newer code was sent: the one entered is no longer valid (no attempt is spent).
        raise OtpError("invalid_code", 400, remaining_attempts=MAX_ATTEMPTS - challenge.attempts)
    db.refresh(challenge)
    return challenge


def resend(db: Session, challenge_id: str) -> tuple[OtpChallenge, str]:
    """Issue a fresh code on the same challenge, invalidating the previous one."""
    challenge = _get_open_challenge(db, challenge_id)
    if challenge.send_count >= MAX_SENDS:
        raise OtpError("resend_limit_reached", 429)
    now = utc_now()
    available_at = resend_available_at(challenge)
    if now < available_at:
        raise OtpError("resend_too_soon", 429, resend_available_at=available_at.isoformat())

    code = generate_code()
    # One conditional UPDATE replaces the code: the WHERE requires the send_count read above, so when
    # two resends overlap only the first one matches; the other gets resend_too_soon and sends nothing.
    replaced = db.execute(
        update(OtpChallenge)
        .where(
            OtpChallenge.id == challenge.id,
            OtpChallenge.consumed_at.is_(None),
            OtpChallenge.locked_at.is_(None),
            OtpChallenge.send_count == challenge.send_count,
        )
        .values(
            code_hash=hash_code(challenge.id, code),
            send_count=OtpChallenge.send_count + 1,
            last_sent_at=now,
            expires_at=now + CODE_TTL,
        )
    ).rowcount
    db.refresh(challenge)
    if replaced != 1:
        if challenge.consumed_at is not None:
            raise OtpError("invalid_challenge", 404)
        if challenge.locked_at is not None:
            raise OtpError("too_many_attempts", 429)
        raise OtpError("resend_too_soon", 429, resend_available_at=resend_available_at(challenge).isoformat())
    return challenge, code
