"""Storage of uploaded PDF files on disk, encrypted (app/services/crypto.py).

The bytes are encrypted in memory before they are written; no decrypted copy is ever written to disk.
The text is extracted from the in-memory upload before saving, so the analysis never reads these files.
"""

import uuid
from pathlib import Path

from fastapi import UploadFile

from app.database import BACKEND_DIR
from app.errors.documents import FileTooLargeError
from app.services import crypto

UPLOAD_DIR = BACKEND_DIR / "uploads"
# Per-file upload limit. The single place to change it on the backend.
MAX_UPLOAD_MB = 50
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
CHUNK_SIZE = 1024 * 1024


async def read_upload_limited(file: UploadFile, max_bytes: int = MAX_UPLOAD_BYTES) -> bytes:
    """Read an upload into memory, stopping as soon as it exceeds max_bytes (FileTooLargeError, no file name)."""
    chunks = []
    total = 0
    while chunk := await file.read(CHUNK_SIZE):
        total += len(chunk)
        if total > max_bytes:
            raise FileTooLargeError(max_bytes // (1024 * 1024))
        chunks.append(chunk)
    return b"".join(chunks)


def is_pdf(data: bytes) -> bool:
    """Check the PDF magic bytes instead of trusting the file extension."""
    return data.startswith(b"%PDF-")


def save_pdf(company_id: int, data: bytes) -> Path:
    """Encrypt the PDF and write it under a random name; the original file name is never used in the path."""
    company_dir = UPLOAD_DIR / str(company_id)
    company_dir.mkdir(parents=True, exist_ok=True)
    path = company_dir / f"{uuid.uuid4().hex}.pdf.enc"
    path.write_bytes(crypto.encrypt_bytes(data))
    return path


def load_pdf(path: str | Path) -> bytes:
    """The original PDF bytes, decrypted in memory. Raises crypto.DecryptionError on a modified file or wrong key."""
    return crypto.decrypt_bytes(Path(path).read_bytes())


def delete_file(path: str | Path) -> None:
    """Remove a stored file; a file that is already gone is not an error."""
    Path(path).unlink(missing_ok=True)
