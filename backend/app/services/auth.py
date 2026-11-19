"""Passwords, login sessions, and the get_current_user dependency."""

import hashlib
import secrets
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.auth_models import AuthSession, PasswordResetToken, User
from app.database import get_db
from app.models import utc_now

SESSION_TTL = timedelta(days=7)
RESET_TOKEN_TTL = timedelta(minutes=15)

_hasher = PasswordHasher()
# Checked when the email is unknown, so both failure paths take about the same time.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))
_bearer = HTTPBearer(auto_error=False)


def auth_error(status_code: int, code: str, message: str, **extra) -> HTTPException:
    """Error response with a machine-readable code: {"detail": {"code", "message", ...}}."""
    return HTTPException(status_code=status_code, detail={"code": code, "message": message, **extra})


def normalize_email(email: str) -> str:
    return email.strip().lower()


def mask_email(email: str) -> str:
    """s***@example.com"""
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def verify_password_for_unknown_user(password: str) -> None:
    """Does the same work as a real check, so response time doesn't reveal whether an email exists."""
    verify_password(_DUMMY_HASH, password)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, user: User) -> tuple[str, AuthSession]:
    """Create a session and return the plain bearer token (shown to the client once)."""
    token = secrets.token_urlsafe(32)
    session = AuthSession(user_id=user.id, token_hash=_hash_token(token), expires_at=utc_now() + SESSION_TTL)
    db.add(session)
    return token, session


def revoke_all_sessions(db: Session, user: User) -> None:
    """Log the user out everywhere."""
    db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))


def create_reset_token(db: Session, user: User) -> tuple[str, PasswordResetToken]:
    """Issue a single-use reset token, replacing any unused ones. Returns the plain token once."""
    db.execute(
        delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
    )
    token = secrets.token_urlsafe(32)
    reset = PasswordResetToken(
        user_id=user.id, token_hash=_hash_token(token), expires_at=utc_now() + RESET_TOKEN_TTL
    )
    db.add(reset)
    return token, reset


def consume_reset_token(db: Session, token: str) -> User | None:
    """Mark the token used and return its user, or None if it is unknown, used, or expired."""
    now = utc_now()
    # Conditional update, so two requests can't both use the same token.
    reset_id = db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.token_hash == _hash_token(token),
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
        .values(used_at=now)
        .returning(PasswordResetToken.id)
    ).scalar_one_or_none()
    if reset_id is None:
        return None
    return db.get(PasswordResetToken, reset_id).user


def get_current_session(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> AuthSession:
    """Dependency: the session for "Authorization: Bearer <token>", or 401."""
    unauthorized = auth_error(status.HTTP_401_UNAUTHORIZED, "unauthorized", "Missing or invalid session token.")
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == _hash_token(credentials.credentials)))
    if session is None:
        raise unauthorized
    if utc_now() >= session.expires_at:
        db.delete(session)
        db.commit()
        raise unauthorized
    if not session.user.is_active:
        raise unauthorized
    return session


def get_current_user(session: AuthSession = Depends(get_current_session)) -> User:
    """Dependency for protected endpoints."""
    return session.user


def require_policy_consent(user: User = Depends(get_current_user)) -> User:
    """Dependency for endpoints that take company data or send it to the AI model: the current
    version of the terms of use and privacy policy must be accepted, or 403 policy_not_accepted.

    Reading and deleting stay open, so a user who has not accepted a new version can still delete their data.
    """
    if not user.policy_accepted:
        raise auth_error(
            status.HTTP_403_FORBIDDEN,
            "policy_not_accepted",
            "Accept the current terms of use and privacy policy first.",
            current_policy_version=user.current_policy_version,
        )
    return user
