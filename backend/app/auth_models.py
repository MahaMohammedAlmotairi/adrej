"""ORM models for accounts, policy acceptances, login sessions, and email OTP challenges."""

from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app import policy
from app.database import Base
from app.models import Company, UTCDateTime, utc_now


class User(Base):
    """A login account. Inactive until the email is verified by OTP. One user per company."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    company: Mapped[Company] = relationship()
    policy_acceptances: Mapped[list["PolicyAcceptance"]] = relationship(
        back_populates="user", order_by="PolicyAcceptance.accepted_at"
    )

    @property
    def current_policy_acceptance(self) -> "PolicyAcceptance | None":
        """The user's acceptance of the current policy version, if any."""
        return next(
            (a for a in self.policy_acceptances if a.policy_version == policy.CURRENT_POLICY_VERSION), None
        )

    @property
    def policy_accepted(self) -> bool:
        return self.current_policy_acceptance is not None

    @property
    def policy_accepted_at(self) -> datetime | None:
        acceptance = self.current_policy_acceptance
        return acceptance.accepted_at if acceptance else None

    @property
    def policy_accepted_language(self) -> str | None:
        """The language ("ar" or "en") the current version was accepted in; None until then."""
        acceptance = self.current_policy_acceptance
        return acceptance.language if acceptance else None

    @property
    def current_policy_version(self) -> str:
        return policy.CURRENT_POLICY_VERSION


class PolicyAcceptance(Base):
    """One acceptance of one version of the terms of use and privacy policy.

    Rows are only added, never changed or deleted, so they show which version a user had
    accepted before their documents were uploaded and sent to the AI model.
    """

    __tablename__ = "policy_acceptances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    policy_version: Mapped[str] = mapped_column(String(32))
    accepted_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    # The interface language the text was shown in ("ar" or "en"). Every new row has it (validated in
    # AcceptPolicyIn); rows saved before this column (2026-11-28) are NULL: the language was not recorded.
    language: Mapped[str | None] = mapped_column(String(2))

    user: Mapped[User] = relationship(back_populates="policy_acceptances")


class AuthSession(Base):
    """A login session. Only the SHA-256 hash of the bearer token is stored."""

    __tablename__ = "auth_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)

    user: Mapped[User] = relationship()


class OtpChallenge(Base):
    """One pending email code. Only an HMAC of the code is stored."""

    __tablename__ = "otp_challenges"

    # Random URL-safe token, so IDs cannot be guessed or enumerated.
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    # "register" activates the account on success; "login" just starts a session;
    # "reset" leads to a password reset token, never directly to a session.
    purpose: Mapped[str] = mapped_column(String(20))
    code_hash: Mapped[str] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    send_count: Mapped[int] = mapped_column(Integer, default=1)
    last_sent_at: Mapped[datetime] = mapped_column(UTCDateTime)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    consumed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    locked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    user: Mapped[User] = relationship()


class PasswordResetToken(Base):
    """Issued after a correct reset code; lets the user set a new password once.

    Only the SHA-256 hash of the token is stored.
    """

    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    user: Mapped[User] = relationship()
