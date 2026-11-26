"""The signed-in user's company.

A company is created only by POST /auth/register, together with its first user. There is no
POST /companies: it used to create a company without a session (found 2026-11-19, removed).
"""

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth_models import User
from app.models import Company
from app.schemas import CompanyOut
from app.services.auth import get_current_user

router = APIRouter(prefix="/companies", tags=["companies"])


def get_company_or_404(company_id: int, user: User = Depends(get_current_user)) -> Company:
    """Dependency for /companies/{company_id}/...: the signed-in user's own company.

    Any other id answers 404, as if it did not exist, so one company can never read or
    change another company's documents.
    """
    if company_id != user.company_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found.")
    return user.company


@router.get("/{company_id}", response_model=CompanyOut)
def get_company(company: Company = Depends(get_company_or_404)) -> Company:
    """Return one company."""
    return company
