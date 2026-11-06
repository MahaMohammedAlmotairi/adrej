"""The signed-in user's company profile, including the IPO readiness questions."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth_models import User
from app.database import get_db
from app.models import Company
from app.schemas import CompanyOut, CompanyProfileUpdate
from app.services.auth import get_current_user

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("", response_model=CompanyOut)
def get_profile(user: User = Depends(get_current_user)) -> Company:
    """The company profile with profile_complete and missing_fields."""
    return user.company


@router.put("", response_model=CompanyOut)
def update_profile(
    payload: CompanyProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Company:
    """Replace the readiness answers. Omitted fields are cleared (set to null).

    The company name is not edited here; it is set at registration.
    """
    company = user.company
    for field, value in payload.model_dump().items():
        setattr(company, field, value)
    db.commit()
    return company
