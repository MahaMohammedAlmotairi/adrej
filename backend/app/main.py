"""Adrej backend entry point."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app import auth_models  # noqa: F401  (registers auth tables for create_all)
from app.database import SessionLocal, init_db
from app.errors.documents import DocumentError
from app.migrations import encrypt_existing_files
from app.routes import (
    assessments,
    auth,
    companies,
    document_types,
    documents,
    health,
    profile,
    requirements,
)
from app.services import crypto
from app.services.assessment import fail_unfinished_assessments
from app.services.email_sender import EmailConfigError, check_email_settings
from app.services.storage import UPLOAD_DIR

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Stop here, before anything is read or written, when FILE_ENCRYPTION_KEY is missing or invalid.
    # The message never contains the key.
    try:
        crypto.check_key()
    except crypto.EncryptionKeyError as exc:
        raise SystemExit(f"Adrej cannot start: {exc}") from None
    # Same for the email settings: never start with codes that would silently not be emailed.
    try:
        check_email_settings()
    except EmailConfigError as exc:
        raise SystemExit(f"Adrej cannot start: {exc}") from None
    UPLOAD_DIR.mkdir(exist_ok=True)
    init_db()
    encrypt_existing_files(UPLOAD_DIR)  # PDFs uploaded before encryption at rest
    with SessionLocal() as db:
        fail_unfinished_assessments(db)
    yield


app = FastAPI(
    title="Adrej API",
    description="AI-Powered IPO Readiness Evaluation System",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health.router)
app.include_router(requirements.router)
app.include_router(companies.router)
app.include_router(document_types.router)
app.include_router(documents.router)
app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(assessments.router)


@app.exception_handler(crypto.DecryptionError)
async def decryption_failed(request: Request, exc: crypto.DecryptionError) -> JSONResponse:
    """Stored data that was modified or encrypted with another key: a clear error, and the server keeps running."""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": {"code": "decryption_failed", "message": str(exc)}},
    )


@app.exception_handler(DocumentError)
async def document_error(request: Request, exc: DocumentError) -> JSONResponse:
    """Every document error, in the project's error shape {"detail": {"code", "message", ...extra}}."""
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail()})


@app.exception_handler(Exception)
async def internal_error(request: Request, exc: Exception) -> JSONResponse:
    """Any exception no other handler answers (a bug): the project's error shape, never the exception's text.

    The log line names only the exception type and the route; the exception's message can hold anything (document
    text, a path), so it is not repeated here. Starlette still re-raises the exception after this response, so the
    server's own log keeps the traceback for debugging; nothing of it reaches the client.
    """
    logger.error("Unexpected %s on %s %s.", type(exc).__name__, request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": {"code": "internal_error", "message": "Something went wrong on the server. Try again later."}},
    )
