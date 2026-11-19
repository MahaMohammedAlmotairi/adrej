from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth_models import User
from app.database import get_db
from app.models import Company, Document, DocumentPage
from app.routes.companies import get_company_or_404
from app.schemas import DocumentOut, DocumentPageOut, DocumentUploadOut
from app.services import documents as document_service
from app.services.auth import require_policy_consent
from app.services.storage import MAX_UPLOAD_MB, FileTooLargeError

router = APIRouter(prefix="/companies/{company_id}/documents", tags=["documents"])


@router.post("", response_model=list[DocumentUploadOut], status_code=status.HTTP_201_CREATED)
async def upload_documents(
    document_type: str = Form(...),
    # Repeat the "file" field to send several files for the same document type.
    file: list[UploadFile] = File(...),
    company: Company = Depends(get_company_or_404),
    db: Session = Depends(get_db),
    _consent: User = Depends(require_policy_consent),
) -> list[DocumentUploadOut]:
    """Upload one or more PDFs of the same document type, extract their text, and store them.

    All or nothing: if any file is rejected, none are saved. Needs the current policy accepted.
    """
    try:
        results = await document_service.upload_documents(db, company.id, document_type, file)
    except document_service.InvalidDocumentTypeError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unknown document_type '{document_type}'. See GET /document-types.",
        )
    except (document_service.InvalidFileError, document_service.TooManyFilesError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except FileTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"'{exc.args[0]}' exceeds the {MAX_UPLOAD_MB} MB limit.",
        )

    return [
        DocumentUploadOut(
            id=result.document.id,
            document_type=result.document.document_type,
            original_name=result.document.original_name,
            uploaded_at=result.document.uploaded_at,
            text_length=len(result.document.extracted_text or ""),
            warning=result.warning,
        )
        for result in results
    ]


@router.get("", response_model=list[DocumentOut])
def list_documents(
    company: Company = Depends(get_company_or_404), db: Session = Depends(get_db)
) -> list[DocumentOut]:
    """List the company's documents without their extracted text.

    extracted_text is encrypted, so SQL LENGTH() would measure the ciphertext: the text is decrypted in memory
    and measured here instead.
    """
    stmt = (
        select(
            Document.id,
            Document.document_type,
            Document.original_name,
            Document.uploaded_at,
            Document.extracted_text,
        )
        .where(Document.company_id == company.id)
        .order_by(Document.uploaded_at, Document.id)
    )
    return [
        DocumentOut(
            id=row.id,
            document_type=row.document_type,
            original_name=row.original_name,
            uploaded_at=row.uploaded_at,
            text_length=len(row.extracted_text or ""),
        )
        for row in db.execute(stmt)
    ]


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
