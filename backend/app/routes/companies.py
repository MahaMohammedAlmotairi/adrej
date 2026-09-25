from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Company
from app.schemas import CompanyCreate, CompanyOut

router = APIRouter(prefix="/companies", tags=["companies"])


def get_company_or_404(company_id: int, db: Session = Depends(get_db)) -> Company:
    """Dependency that loads a company by id or responds with 404."""
    company = db.get(Company, company_id)
    if company is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found.")
    return company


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
