"""PDF text extraction with PyMuPDF."""

import logging
import unicodedata

import pymupdf

from app.errors.documents import CorruptedFileError, PasswordProtectedFileError

logger = logging.getLogger(__name__)

# Below this many non-whitespace characters the PDF is probably a scanned image.
MIN_TEXT_CHARS = 50


def extract_pages(data: bytes) -> list[str]:
    """Return the text of each page in order (the first item is page 1).

    Raises PasswordProtectedFileError when the PDF needs a password to open, and CorruptedFileError when PyMuPDF
    cannot read it (FileDataError, FzErrorBase). The library's message is not kept (it is not for the user); only
    its type is logged.
    """
    try:
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass:
                raise PasswordProtectedFileError()
            pages = [page.get_text("text") for page in doc]
    except (pymupdf.FileDataError, pymupdf.mupdf.FzErrorBase) as exc:
        # Only PyMuPDF's own read errors; anything else is a bug and is not hidden here.
        logger.warning("A PDF could not be read (%s).", type(exc).__name__)
        raise CorruptedFileError() from None
    # PDFs often store Arabic as presentation forms (shaped glyphs such as U+FEB7).
    # NFKC maps them back to the base letters so the text can be searched and analysed.
    return [unicodedata.normalize("NFKC", page).strip() for page in pages]


def join_pages(pages: list[str]) -> str:
    """Return the text of all pages, separated by blank lines."""
    return "\n\n".join(pages).strip()


def is_probably_scanned(text: str) -> bool:
    return len("".join(text.split())) < MIN_TEXT_CHARS
