from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Company, Document, DocumentPage
from app.routes.companies import get_company_or_404
from app.schemas import DocumentOut, DocumentPageOut, DocumentUploadOut
from app.services import documents as document_service
from app.services.storage import MAX_UPLOAD_BYTES, FileTooLargeError

router = APIRouter(prefix="/companies/{company_id}/documents", tags=["documents"])


@router.post("", response_model=DocumentUploadOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    document_type: str = Form(...),
    file: UploadFile = File(...),
    company: Company = Depends(get_company_or_404),
    db: Session = Depends(get_db),
) -> DocumentUploadOut:
    """Upload a PDF, extract its text, and store it for the company."""
    try:
        result = await document_service.upload_document(db, company.id, document_type, file)
    except document_service.InvalidDocumentTypeError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unknown document_type '{document_type}'. See GET /document-types.",
        )
    except document_service.InvalidFileError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except FileTooLargeError:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds the {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit.",
        )

    document = result.document
    return DocumentUploadOut(
        id=document.id,
        document_type=document.document_type,
        original_name=document.original_name,
        uploaded_at=document.uploaded_at,
        text_length=len(document.extracted_text or ""),
        warning=result.warning,
    )


@router.get("", response_model=list[DocumentOut])
def list_documents(
    company: Company = Depends(get_company_or_404), db: Session = Depends(get_db)
) -> list[DocumentOut]:
    """List the company's documents without their extracted text."""
    stmt = (
        select(
            Document.id,
            Document.document_type,
            Document.original_name,
            Document.uploaded_at,
            func.coalesce(func.length(Document.extracted_text), 0).label("text_length"),
        )
        .where(Document.company_id == company.id)
        .order_by(Document.uploaded_at, Document.id)
    )
    return [DocumentOut(**row._mapping) for row in db.execute(stmt)]


@router.get("/{document_id}/pages", response_model=list[DocumentPageOut])
def list_document_pages(
    document_id: int,
    company: Company = Depends(get_company_or_404),
    db: Session = Depends(get_db),
) -> list[DocumentPage]:
    """Return the extracted text of each page, with its real page number."""
    document = db.get(Document, document_id)
    if document is None or document.company_id != company.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return document.pages


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: int,
    company: Company = Depends(get_company_or_404),
    db: Session = Depends(get_db),
) -> None:
    """Delete a document's database row and its file on disk."""
    document = db.get(Document, document_id)
    if document is None or document.company_id != company.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    document_service.delete_document(db, document)
