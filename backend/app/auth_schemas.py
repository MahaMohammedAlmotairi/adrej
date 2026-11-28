"""Request and response shapes for /auth endpoints."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.schemas import CompanyOut

COMPANY_NAME_MAX_LENGTH = 150


class RegisterIn(BaseModel):
    email: EmailStr
    # Passwords are taken exactly as typed; only the company name is trimmed.
    password: str = Field(min_length=8, max_length=128)
    company_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=COMPANY_NAME_MAX_LENGTH)
    ]


class LoginIn(BaseModel):
    email: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=128)


class VerifyOtpIn(BaseModel):
    challenge_id: str = Field(min_length=1, max_length=64)
    code: str = Field(pattern=r"^\d{6}$")


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    reset_token: str = Field(min_length=1, max_length=100)
    # Same rules as RegisterIn.password, and likewise not trimmed.
    new_password: str = Field(min_length=8, max_length=128)


class ResetTokenOut(BaseModel):
    reset_token: str
    expires_at: datetime


class ResendOtpIn(BaseModel):
    challenge_id: str = Field(min_length=1, max_length=64)


class ChallengeOut(BaseModel):
    challenge_id: str
    masked_email: str
    # "register": verifying activates the account. "login": verifying starts a session.
    # "reset": verify with /auth/reset-password/verify to get a reset token.
    purpose: Literal["register", "login", "reset"]
    expires_at: datetime
    resend_available_at: datetime


class ResendOut(BaseModel):
    resend_available_at: datetime
    expires_at: datetime


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    is_active: bool
    created_at: datetime
    # Terms of use and privacy policy: accepted means accepted in its current version.
    policy_accepted: bool
    policy_accepted_at: datetime | None
    # "ar" or "en", the language the current version was accepted in; None until accepted.
    policy_accepted_language: Literal["ar", "en"] | None
    current_policy_version: str


class AcceptPolicyIn(BaseModel):
    # The current_policy_version the client received from the backend and showed to the user.
    policy_version: str = Field(min_length=1, max_length=32)
    # The interface language the policy was shown in: the frontend's two string tables. Any other value is 422.
    language: Literal["ar", "en"]


class MeOut(BaseModel):
    user: UserOut
    company: CompanyOut


class SessionOut(MeOut):
    token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime
