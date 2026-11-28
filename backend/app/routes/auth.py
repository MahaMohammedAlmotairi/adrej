"""Registration and login with an emailed one-time code.

Handlers are sync (def) on purpose: FastAPI runs them in a thread pool, so a slow
SMTP send blocks only that request, not the event loop.
"""

import secrets

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth_models import AuthSession, OtpChallenge, PolicyAcceptance, User
from app.auth_schemas import (
    AcceptPolicyIn,
    ChallengeOut,
    ForgotPasswordIn,
    LoginIn,
    MeOut,
    RegisterIn,
    ResendOtpIn,
    ResendOut,
    ResetPasswordIn,
    ResetTokenOut,
    SessionOut,
    UserOut,
    VerifyOtpIn,
)
from app.database import get_db
from app import policy
from app.models import Company, utc_now
from app.schemas import CompanyOut
from app.services import otp
from app.services.auth import (
    auth_error,
    consume_reset_token,
    create_reset_token,
    create_session,
    get_current_session,
    get_current_user,
    hash_password,
    mask_email,
    normalize_email,
    revoke_all_sessions,
    verify_password,
    verify_password_for_unknown_user,
)
from app.services.email_sender import EmailBackend, EmailSendError, get_email_backend, send_otp_email

router = APIRouter(prefix="/auth", tags=["auth"])

CODE_TTL_MINUTES = int(otp.CODE_TTL.total_seconds() // 60)


def _otp_http_error(error: otp.OtpError) -> HTTPException:
    messages = {
        "invalid_challenge": "This verification request is no longer valid. Log in again.",
        "too_many_attempts": "Too many wrong codes. Log in again to get a new code.",
        "expired": "The code has expired. Request a new code.",
        "invalid_code": "The code is incorrect.",
        "resend_too_soon": "Please wait before requesting another code.",
        "resend_limit_reached": "Too many codes sent. Log in again.",
    }
    return auth_error(error.status_code, error.code, messages[error.code], **error.extra)


def _email_failed() -> HTTPException:
    return auth_error(
        status.HTTP_502_BAD_GATEWAY, "email_send_failed", "The verification email could not be sent. Try again."
    )


def _send_code(backend: EmailBackend, to: str, code: str, purpose: str) -> None:
    send_otp_email(backend, to, code, CODE_TTL_MINUTES, purpose)


def _session_out(token: str, session: AuthSession, user: User) -> SessionOut:
    return SessionOut(
        token=token,
        expires_at=session.expires_at,
        user=UserOut.model_validate(user),
        company=CompanyOut.model_validate(user.company),
    )


def _challenge_out(challenge: OtpChallenge, email: str) -> ChallengeOut:
    return ChallengeOut(
        challenge_id=challenge.id,
        masked_email=mask_email(email),
        purpose=challenge.purpose,
        expires_at=challenge.expires_at,
        resend_available_at=otp.resend_available_at(challenge),
    )


@router.post("/register", response_model=ChallengeOut, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterIn,
    db: Session = Depends(get_db),
    email_backend: EmailBackend = Depends(get_email_backend),
) -> ChallengeOut:
    """Create an inactive account and its company, then email a verification code."""
    email = normalize_email(payload.email)
    user = db.scalar(select(User).where(User.email == email))
    if user is not None and user.is_active:
        raise auth_error(status.HTTP_409_CONFLICT, "email_taken", "An account with this email already exists.")

    created = user is None
    if created:
        company = Company(name=payload.company_name)
        db.add(company)
        db.flush()
        user = User(email=email, password_hash=hash_password(payload.password), company_id=company.id)
        db.add(user)
    else:
        # Unverified accounts prove nothing about ownership, so the latest sign-up wins.
        # The account still only activates through a code sent to this email.
        user.password_hash = hash_password(payload.password)
        user.company.name = payload.company_name

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise auth_error(status.HTTP_409_CONFLICT, "email_taken", "An account with this email already exists.")

    challenge, code = otp.create_challenge(db, user, "register")
    db.commit()

    try:
        _send_code(email_backend, email, code, challenge.purpose)
    except EmailSendError:
        # Leave nothing usable behind; a brand-new account is removed entirely.
        db.delete(challenge)
        if created:
            company = user.company
            db.delete(user)
            db.delete(company)
        db.commit()
        raise _email_failed()

    return _challenge_out(challenge, email)


@router.post("/login", response_model=ChallengeOut)
def login(
    payload: LoginIn,
    db: Session = Depends(get_db),
    email_backend: EmailBackend = Depends(get_email_backend),
) -> ChallengeOut:
    """Check the password, then email a code. Unverified accounts get a verification code instead."""
    email = normalize_email(payload.email)
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        verify_password_for_unknown_user(payload.password)
    if user is None or not verify_password(user.password_hash, payload.password):
        # Same response for unknown email and wrong password.
        raise auth_error(status.HTTP_401_UNAUTHORIZED, "invalid_credentials", "Incorrect email or password.")

    challenge, code = otp.create_challenge(db, user, "login" if user.is_active else "register")
    db.commit()

    try:
        _send_code(email_backend, email, code, challenge.purpose)
    except EmailSendError:
        db.delete(challenge)
        db.commit()
        raise _email_failed()

    return _challenge_out(challenge, email)


@router.post("/verify-otp", response_model=SessionOut)
def verify_otp(payload: VerifyOtpIn, db: Session = Depends(get_db)) -> SessionOut:
    """Check the code; activate the account if this was a registration; start a session.

    Reset challenges are refused here, so a reset code can't sign in without a new password.
    """
    try:
        challenge = otp.verify(db, payload.challenge_id, payload.code, {"register", "login"})
    except otp.OtpError as error:
        raise _otp_http_error(error)

    user = challenge.user
    if challenge.purpose == "register" and not user.is_active:
        user.is_active = True
        user.verified_at = utc_now()
    token, session = create_session(db, user)
    db.commit()
    return _session_out(token, session, user)


@router.post("/resend-otp", response_model=ResendOut)
def resend_otp(
    payload: ResendOtpIn,
    db: Session = Depends(get_db),
    email_backend: EmailBackend = Depends(get_email_backend),
) -> ResendOut:
    """Send a new code for the same challenge. The previous code stops working."""
    try:
        challenge, code = otp.resend(db, payload.challenge_id)
    except otp.OtpError as error:
        raise _otp_http_error(error)
    db.commit()

    try:
        _send_code(email_backend, challenge.user.email, code, challenge.purpose)
    except EmailSendError:
        db.delete(challenge)
        db.commit()
        raise _email_failed()

    return ResendOut(resend_available_at=otp.resend_available_at(challenge), expires_at=challenge.expires_at)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(session: AuthSession = Depends(get_current_session), db: Session = Depends(get_db)) -> Response:
    """End the current session; its token stops working immediately."""
    # Same DB session as the dependency's: FastAPI caches get_db within a request.
    db.delete(session)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(get_current_user)) -> MeOut:
    """The signed-in user (with the policy consent status) and their company."""
    return _me_out(user)


@router.post("/accept-policy", response_model=MeOut)
def accept_policy(
    payload: AcceptPolicyIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> MeOut:
    """Record that the user accepted the terms of use and privacy policy.

    policy_version must be the current_policy_version the client received (and showed); an
    older one is refused, so nobody is recorded as accepting a text they were not shown.
    Accepting a version already accepted adds no second row (the first language is kept).
    language is the interface language the text was shown in ("ar" or "en"), stored with the acceptance.
    """
    if payload.policy_version != policy.CURRENT_POLICY_VERSION:
        raise auth_error(
            status.HTTP_409_CONFLICT,
            "policy_version_mismatch",
            "The policy has changed. Reload the page and read the current version.",
            current_policy_version=policy.CURRENT_POLICY_VERSION,
        )
    if not user.policy_accepted:
        db.add(PolicyAcceptance(user=user, policy_version=payload.policy_version, language=payload.language))
        db.commit()
    return _me_out(user)


def _me_out(user: User) -> MeOut:
    return MeOut(user=UserOut.model_validate(user), company=CompanyOut.model_validate(user.company))


@router.post("/forgot-password", response_model=ChallengeOut)
def forgot_password(
    payload: ForgotPasswordIn,
    db: Session = Depends(get_db),
    email_backend: EmailBackend = Depends(get_email_backend),
) -> ChallengeOut:
    """Email a password reset code.

    Unknown emails get a response of the same shape, but nothing is stored or sent;
    verifying or resending that challenge later fails with invalid_challenge.
    """
    email = normalize_email(payload.email)
    user = db.scalar(select(User).where(User.email == email))
    now = utc_now()
    if user is None:
        return ChallengeOut(
            challenge_id=secrets.token_urlsafe(32),
            masked_email=mask_email(email),
            purpose="reset",
            expires_at=now + otp.CODE_TTL,
            resend_available_at=now + otp.RESEND_COOLDOWN,
        )

    # Repeated requests within the resend cooldown reuse the pending challenge instead
    # of emailing again, so this endpoint can't be used to flood someone's inbox.
    pending = db.scalar(
        select(OtpChallenge)
        .where(
            OtpChallenge.user_id == user.id,
            OtpChallenge.purpose == "reset",
            OtpChallenge.consumed_at.is_(None),
            OtpChallenge.locked_at.is_(None),
        )
        .order_by(OtpChallenge.created_at.desc())
    )
    if pending is not None and now < otp.resend_available_at(pending):
        return _challenge_out(pending, email)

    challenge, code = otp.create_challenge(db, user, "reset")
    db.commit()

    try:
        _send_code(email_backend, email, code, challenge.purpose)
    except EmailSendError:
        db.delete(challenge)
        db.commit()
        raise _email_failed()

    return _challenge_out(challenge, email)


@router.post("/reset-password/verify", response_model=ResetTokenOut)
def verify_reset_code(payload: VerifyOtpIn, db: Session = Depends(get_db)) -> ResetTokenOut:
    """Check a reset code (same rules as verify-otp) and issue a 15-minute, single-use reset token.

    No session is created here.
    """
    try:
        challenge = otp.verify(db, payload.challenge_id, payload.code, {"reset"})
    except otp.OtpError as error:
        raise _otp_http_error(error)

    token, reset = create_reset_token(db, challenge.user)
    db.commit()
    return ResetTokenOut(reset_token=token, expires_at=reset.expires_at)


@router.post("/reset-password", response_model=SessionOut)
def reset_password(payload: ResetPasswordIn, db: Session = Depends(get_db)) -> SessionOut:
    """Set a new password, log out everywhere, and sign in with a fresh session."""
    user = consume_reset_token(db, payload.reset_token)
    if user is None:
        db.rollback()
        raise auth_error(
            status.HTTP_400_BAD_REQUEST,
            "invalid_reset_token",
            "This password reset request has expired or was already used. Start again.",
        )

    user.password_hash = hash_password(payload.new_password)
    revoke_all_sessions(db, user)
    # Pending codes were issued under the old password; drop them too.
    db.execute(delete(OtpChallenge).where(OtpChallenge.user_id == user.id, OtpChallenge.consumed_at.is_(None)))
    if not user.is_active:
        # Getting here required a code sent to this email, which proves ownership.
        user.is_active = True
        user.verified_at = utc_now()

    token, session = create_session(db, user)
    db.commit()
    return _session_out(token, session, user)
