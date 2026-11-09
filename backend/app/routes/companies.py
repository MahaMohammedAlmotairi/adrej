from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth_models import User
from app.database import get_db
from app.models import Company
from app.schemas import CompanyCreate, CompanyOut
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


@router.post("", response_model=CompanyOut, status_code=status.HTTP_201_CREATED)
def create_company(payload: CompanyCreate, db: Session = Depends(get_db)) -> Company:
    """Create a company profile."""
    company = Company(**payload.model_dump())
    db.add(company)
    db.commit()
    return company


@router.get("/{company_id}", response_model=CompanyOut)
def get_company(company: Company = Depends(get_company_or_404)) -> Company:
    """Return one company."""
    return company
