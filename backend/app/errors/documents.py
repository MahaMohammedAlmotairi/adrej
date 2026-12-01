"""Errors of document upload, extraction, storage and lookup.

One handler in app/main.py turns every DocumentError into the project's error shape:
{"detail": {"code", "message", ...extra}}, the same as auth_error() in app/services/auth.py.

Rules for every message and extra field: never the document's content or extracted text, the server path or
stored file name (uuid), the encryption key, or a library's own error text. The only file name ever sent back is
the user's original one (file_name), so the screen can say which file of a multi-file upload was refused.
"""


class DocumentError(Exception):
    """Base class. Subclasses set code, status_code and message; the message is safe to show to the user."""

    code = "document_error"
    status_code = 400
    message = "The document could not be processed."

    def __init__(self, file_name: str | None = None, **extra):
        super().__init__(self.code)  # str(exc) is only the code: nothing a log line could leak
        self.file_name = file_name
        self.extra = extra

    def detail(self) -> dict:
        detail = {"code": self.code, "message": self.message, **self.extra}
        if self.file_name is not None:
            detail["file_name"] = self.file_name
        return detail


class DocumentTypeNotAllowedError(DocumentError):
    """The type is unknown or only used after the advisors (not offered by GET /document-types)."""

    code = "document_type_not_allowed"
    status_code = 422
    message = "This document type cannot be uploaded. See GET /document-types."


class TooManyFilesError(DocumentError):
    code = "too_many_files"
    status_code = 400

    def __init__(self, max_files: int):
        super().__init__(max_files=max_files)
        self.message = f"At most {max_files} files can be uploaded at once."


class FileTooLargeError(DocumentError):
    code = "file_too_large"
    status_code = 413

    def __init__(self, max_mb: int, file_name: str | None = None):
        super().__init__(file_name, max_mb=max_mb)
        self.message = f"The file exceeds the {max_mb} MB limit."


class EmptyFileError(DocumentError):
    code = "empty_file"
    status_code = 422
    message = "The file is empty."


class UnsupportedFileTypeError(DocumentError):
    """Not a PDF, judged by the file's first bytes, not its extension."""

    code = "unsupported_file_type"
    status_code = 415
    message = "The file is not a PDF."


class PasswordProtectedFileError(DocumentError):
    code = "password_protected_file"
    status_code = 422
    message = "The PDF is password-protected. Upload a copy without a password."


class CorruptedFileError(DocumentError):
    """PyMuPDF cannot read the PDF (FileDataError, FzErrorBase); the library's message is never sent."""

    code = "corrupted_file"
    status_code = 422
    message = "The PDF could not be read. It may be damaged."


class DocumentNotFoundError(DocumentError):
    """Missing, or belongs to another company: the same answer, so its existence is not revealed."""

    code = "document_not_found"
    status_code = 404
    message = "Document not found."


class DocumentStorageError(DocumentError):
    """The encrypted file could not be written. The reason is logged on the server, never sent."""

    code = "document_storage_failed"
    status_code = 500
    message = "The document could not be saved. Try again later."
