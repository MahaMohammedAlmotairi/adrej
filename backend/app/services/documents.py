"""Document upload and deletion: validation, text extraction, and storage."""

from dataclasses import dataclass

from fastapi import UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.models import Document, DocumentPage
from app.services import extractor, storage
from app.services.document_types import get_allowed_document_types

ORIGINAL_NAME_MAX_LENGTH = 255
SCANNED_PDF_WARNING = (
    "Little or no text could be extracted. This may be a scanned PDF that needs OCR."
)


class InvalidDocumentTypeError(Exception):
    pass


class InvalidFileError(Exception):
    pass


@dataclass
class UploadResult:
    document: Document
    warning: str | None


async def upload_document(
    db: Session, company_id: int, document_type: str, file: UploadFile
) -> UploadResult:
    """Validate the upload, extract its text, save it to disk, and record it in the database.

    Raises InvalidDocumentTypeError, InvalidFileError, or storage.FileTooLargeError.
    """
    if document_type not in get_allowed_document_types(db):
        raise InvalidDocumentTypeError(document_type)

    data = await storage.read_upload_limited(file)
    if not data:
        raise InvalidFileError("The uploaded file is empty.")
    if not storage.is_pdf(data):
        raise InvalidFileError("The uploaded file is not a PDF.")

    try:
        pages = await run_in_threadpool(extractor.extract_pages, data)
    except extractor.ExtractionError as exc:
        raise InvalidFileError(str(exc)) from exc
    text = extractor.join_pages(pages)

    path = storage.save_pdf(company_id, data)
    document = Document(
        company_id=company_id,
        document_type=document_type,
        original_name=(file.filename or "unnamed.pdf")[:ORIGINAL_NAME_MAX_LENGTH],
        file_path=str(path),
        extracted_text=text,
        pages=[
            DocumentPage(page_number=number, text=page_text)
            for number, page_text in enumerate(pages, start=1)
        ],
    )
    try:
        db.add(document)
        db.commit()
    except Exception:
        # Do not leave an orphaned file behind if the row could not be saved.
        db.rollback()
        storage.delete_file(path)
        raise

    warning = SCANNED_PDF_WARNING if extractor.is_probably_scanned(text) else None
    return UploadResult(document=document, warning=warning)


def delete_document(db: Session, document: Document) -> None:
    """Delete the database row first, then the file on disk."""
    path = document.file_path
    db.delete(document)
    db.commit()
    storage.delete_file(path)
