"""Document upload and deletion: validation, text extraction, and storage."""

from dataclasses import dataclass

from fastapi import UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import Document, DocumentPage
from app.services import extractor, storage
from app.services.document_types import get_allowed_document_types

ORIGINAL_NAME_MAX_LENGTH = 255
# Files are processed one at a time, so this bounds request size, not memory.
MAX_FILES_PER_UPLOAD = 20
SCANNED_PDF_WARNING = (
    "Little or no text could be extracted. This may be a scanned PDF that needs OCR."
)


class InvalidDocumentTypeError(Exception):
    pass


class InvalidFileError(Exception):
    pass


class TooManyFilesError(Exception):
    pass


@dataclass
class UploadResult:
    document: Document
    warning: str | None


async def upload_documents(
    db: Session, company_id: int, document_type: str, files: list[UploadFile]
) -> list[UploadResult]:
    """Validate each upload, extract its text, save it to disk, and record all of them.

    All or nothing: if any file is rejected, none are kept. Error messages name the file.
    Raises InvalidDocumentTypeError, TooManyFilesError, InvalidFileError, or
    storage.FileTooLargeError (with the file name as its argument).
    """
    if document_type not in get_allowed_document_types(db):
        raise InvalidDocumentTypeError(document_type)
    if len(files) > MAX_FILES_PER_UPLOAD:
        raise TooManyFilesError(f"At most {MAX_FILES_PER_UPLOAD} files can be uploaded at once.")

    saved_paths = []
    documents: list[Document] = []
    texts: list[str] = []
    try:
        # One file at a time, so only one file's bytes are in memory.
        for file in files:
            name = (file.filename or "unnamed.pdf")[:ORIGINAL_NAME_MAX_LENGTH]
            pages, path = await _validate_and_save(company_id, file, name)
            saved_paths.append(path)
            text = extractor.join_pages(pages)
            texts.append(text)
            documents.append(
                Document(
                    company_id=company_id,
                    document_type=document_type,
                    original_name=name,
                    file_path=str(path),
                    extracted_text=text,
                    pages=[
                        DocumentPage(page_number=number, text=page_text)
                        for number, page_text in enumerate(pages, start=1)
                    ],
                )
            )
        db.add_all(documents)
        db.commit()
    except Exception:
        # Do not leave orphaned files behind if any file or the database write failed.
        db.rollback()
        for path in saved_paths:
            storage.delete_file(path)
        raise

    return [
        UploadResult(document=document, warning=SCANNED_PDF_WARNING if extractor.is_probably_scanned(text) else None)
        for document, text in zip(documents, texts)
    ]


async def _validate_and_save(company_id: int, file: UploadFile, name: str):
    """Read, check, and extract one upload, then write it to disk. Returns (pages, path)."""
    try:
        data = await storage.read_upload_limited(file)
    except storage.FileTooLargeError:
        raise storage.FileTooLargeError(name)
    if not data:
        raise InvalidFileError(f"'{name}' is empty.")
    if not storage.is_pdf(data):
        raise InvalidFileError(f"'{name}' is not a PDF.")

    try:
        pages = await run_in_threadpool(extractor.extract_pages, data)
    except extractor.ExtractionError as exc:
        raise InvalidFileError(f"'{name}': {exc}") from exc

    return pages, storage.save_pdf(company_id, data)


def delete_document(db: Session, document: Document) -> None:
    """Delete the database rows first, then the file on disk.

    SQL deletes instead of db.delete(): the ORM cascade would load the pages and decrypt their text, so a document
    whose stored text cannot be decrypted (modified, or another key) could never be deleted.
    """
    path = document.file_path
    db.execute(delete(DocumentPage).where(DocumentPage.document_id == document.id))
    db.execute(delete(Document).where(Document.id == document.id))
    db.commit()
    storage.delete_file(path)
