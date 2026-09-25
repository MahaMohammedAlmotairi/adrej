from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.document_types import get_allowed_document_types

router = APIRouter(prefix="/document-types", tags=["documents"])


@router.get("", response_model=list[str])
def list_document_types(db: Session = Depends(get_db)) -> list[str]:
    """Document types allowed for upload (the source for the upload dropdown)."""
    return get_allowed_document_types(db)
