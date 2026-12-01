"""Document upload and deletion: validation, text extraction, and storage."""

import logging
from dataclasses import dataclass

from fastapi import UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.errors.documents import (
    DocumentError,
    DocumentStorageError,
    DocumentTypeNotAllowedError,
    EmptyFileError,
    TooManyFilesError,
    UnsupportedFileTypeError,
)
from app.models import Document, DocumentPage
from app.services import extractor, storage
from app.services.document_types import get_allowed_document_types

ORIGINAL_NAME_MAX_LENGTH = 255
# Files are processed one at a time, so this bounds request size, not memory.
MAX_FILES_PER_UPLOAD = 20
SCANNED_PDF_WARNING = (
    "Little or no text could be extracted. This may be a scanned PDF that needs OCR."
)

logger = logging.getLogger(__name__)


@dataclass
class UploadResult:
    document: Document
    warning: str | None


async def upload_documents(
    db: Session, company_id: int, document_type: str, files: list[UploadFile]
) -> list[UploadResult]:
    """Validate each upload, extract its text, save it to disk, and record all of them.

    All or nothing: if any file is rejected, none are kept. Raises a DocumentError (app/errors/documents.py);
    an error about one file carries that file's original name in file_name.
    """
    if document_type not in get_allowed_document_types(db):
        raise DocumentTypeNotAllowedError()
    if len(files) > MAX_FILES_PER_UPLOAD:
        raise TooManyFilesError(MAX_FILES_PER_UPLOAD)

    saved_paths = []
    documents: list[Document] = []
    texts: list[str] = []
    try:
        # One file at a time, so only one file's bytes are in memory.
        for file in files:
            name = (file.filename or "unnamed.pdf")[:ORIGINAL_NAME_MAX_LENGTH]
            try:
                pages, path = await _validate_and_save(company_id, file)
            except DocumentError as exc:
                exc.file_name = name  # the user's own name, never the stored path
                raise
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
        # Any failure: delete the partly saved files (no orphans on disk), then re-raise the original error.
        db.rollback()
        _remove_saved_files(saved_paths)
        raise  # the original error, never one from the clean-up

    return [
        UploadResult(document=document, warning=SCANNED_PDF_WARNING if extractor.is_probably_scanned(text) else None)
        for document, text in zip(documents, texts)
    ]


def _remove_saved_files(paths: list) -> None:
    """Clean-up after a failed upload. A file that cannot be removed is logged and skipped, so the error the user
    gets is the one that stopped the upload. Nothing is committed yet, so there is no document id: the log names the
    file's position in the upload and the error type, never its path or name."""
    for number, path in enumerate(paths, start=1):
        try:
            storage.delete_file(path)
        except OSError as exc:
            logger.warning(
                "Upload rolled back: stored file %s of %s could not be removed (%s).",
                number, len(paths), type(exc).__name__,
            )


async def _validate_and_save(company_id: int, file: UploadFile):
    """Read, check, and extract one upload, then write it to disk. Returns (pages, path).

    Raises FileTooLargeError, EmptyFileError, UnsupportedFileTypeError, PasswordProtectedFileError,
    CorruptedFileError or DocumentStorageError, without the file name (the caller adds it).
    """
    data = await storage.read_upload_limited(file)
    if not data:
        raise EmptyFileError()
    if not storage.is_pdf(data):
        raise UnsupportedFileTypeError()

    pages = await run_in_threadpool(extractor.extract_pages, data)

    try:
        path = storage.save_pdf(company_id, data)
    except OSError as exc:
        # Disk full, permissions...: the error type only, never the path (it is in the OSError's message).
        logger.error("An uploaded PDF could not be saved (%s).", type(exc).__name__)
        raise DocumentStorageError() from None
    return pages, path


def delete_document(db: Session, document: Document) -> None:
    """Delete the database rows first, then the file on disk.

    SQL deletes instead of db.delete(): the ORM cascade would load the pages and decrypt their text, so a document
    whose stored text cannot be decrypted (modified, or another key) could never be deleted.

    The rows are already gone when the file is removed, so a failure there is not reported to the user (the
    document no longer exists for them): a warning with the document id and the error type, never the path.
    """
    document_id, path = document.id, document.file_path
    db.execute(delete(DocumentPage).where(DocumentPage.document_id == document_id))
    db.execute(delete(Document).where(Document.id == document_id))
    db.commit()
    try:
        storage.delete_file(path)
    except OSError as exc:
        logger.warning("Document %s: its stored file could not be deleted (%s).", document_id, type(exc).__name__)
