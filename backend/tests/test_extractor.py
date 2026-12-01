"""Unit tests for PDF text extraction (run from backend/: python -m pytest)."""

import pymupdf
import pytest

from app.errors.documents import CorruptedFileError, PasswordProtectedFileError
from app.services.extractor import extract_pages, join_pages


def make_pdf(*page_texts: str) -> bytes:
    """Build a small PDF in memory with one page per text."""
    with pymupdf.open() as doc:
        for text in page_texts:
            doc.new_page().insert_text((72, 72), text)
        return doc.tobytes()


def test_extract_pages_keeps_each_page_separately_in_order():
    pages = extract_pages(make_pdf("First page", "Second page", "Third page"))
    assert pages == ["First page", "Second page", "Third page"]


def test_empty_page_is_kept_so_page_numbers_stay_correct():
    pages = extract_pages(make_pdf("First page", "", "Third page"))
    assert pages == ["First page", "", "Third page"]


def test_join_pages_separates_pages_with_a_blank_line():
    assert join_pages(["First page", "Second page"]) == "First page\n\nSecond page"


def test_broken_pdf_raises_corrupted_file_error():
    broken = make_pdf("First page")[:200]  # starts like a PDF, but the rest of the file is cut off
    with pytest.raises(CorruptedFileError):
        extract_pages(broken)


def test_password_protected_pdf_raises_its_own_error():
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), "Locked")
        data = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="o", user_pw="u")
    with pytest.raises(PasswordProtectedFileError):
        extract_pages(data)


def test_owner_password_only_pdf_is_still_read():
    """Only restrictions (no password to open): the text can be read, so it is not refused."""
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), "Restricted but readable")
        data = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="o")
    assert extract_pages(data) == ["Restricted but readable"]


def test_unreadable_pdf_raises_corrupted_file_error_without_the_library_message():
    with pytest.raises(CorruptedFileError) as info:
        extract_pages(b"%PDF-1.7 not a pdf")
    assert str(info.value) == "corrupted_file"
    assert info.value.__cause__ is None


def test_an_error_outside_pymupdf_is_not_hidden(monkeypatch):
    """Only PyMuPDF's read errors become CorruptedFileError; anything else is a bug and is raised as it is."""
    def explode(*args, **kwargs):
        raise RuntimeError("bug")

    monkeypatch.setattr(pymupdf, "open", explode)
    with pytest.raises(RuntimeError):
        extract_pages(b"%PDF-1.7")

