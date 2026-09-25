from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Requirement
from app.schemas import RequirementOut

router = APIRouter(prefix="/requirements", tags=["requirements"])


@router.get("", response_model=list[RequirementOut])
def list_requirements(
    evidence_document: str | None = Query(
        default=None,
        description="Only return items proven by this document type (exact match).",
    ),
    db: Session = Depends(get_db),
) -> list[Requirement]:
    """List checklist requirements, optionally filtered by evidence document type."""
    stmt = select(Requirement).order_by(Requirement.checklist_id)
    if evidence_document is not None:
        stmt = stmt.where(Requirement.evidence_document == evidence_document)
    return list(db.scalars(stmt))
