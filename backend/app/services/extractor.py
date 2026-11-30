"""PDF text extraction with PyMuPDF."""

import unicodedata

import pymupdf

# Below this many non-whitespace characters the PDF is probably a scanned image.
MIN_TEXT_CHARS = 50


class ExtractionError(Exception):
    pass


def extract_pages(data: bytes) -> list[str]:
    """Return the text of each page in order (the first item is page 1)."""
    try:
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            pages = [page.get_text("text") for page in doc]
    except (pymupdf.FileDataError, pymupdf.mupdf.FzErrorBase) as exc:
        raise ExtractionError(f"Could not read the PDF: {exc}") from exc
    # PDFs often store Arabic as presentation forms (shaped glyphs such as U+FEB7).
    # NFKC maps them back to the base letters so the text can be searched and analysed.
    return [unicodedata.normalize("NFKC", page).strip() for page in pages]


def join_pages(pages: list[str]) -> str:
    """Return the text of all pages, separated by blank lines."""
    return "\n\n".join(pages).strip()


def is_probably_scanned(text: str) -> bool:
    return len("".join(text.split())) < MIN_TEXT_CHARS
