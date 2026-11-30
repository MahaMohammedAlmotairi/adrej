"""Unit tests for PDF text extraction (run from backend/: python -m pytest)."""

import pymupdf
import pytest

from app.services.extractor import ExtractionError, extract_pages, join_pages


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


def test_broken_pdf_raises_extraction_error():
    broken = make_pdf("First page")[:200]  # starts like a PDF, but the rest of the file is cut off
    with pytest.raises(ExtractionError):
        extract_pages(broken)
