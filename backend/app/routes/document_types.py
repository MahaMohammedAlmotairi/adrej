from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import DocumentTypeOut
from app.services.document_types import DocumentTypeInfo, describe_document_types

router = APIRouter(prefix="/document-types", tags=["documents"])


@router.get("", response_model=list[DocumentTypeOut])
def list_document_types(db: Session = Depends(get_db)) -> list[DocumentTypeInfo]:
    """Document types allowed for upload, with how the upload screen shows them."""
    return describe_document_types(db)
