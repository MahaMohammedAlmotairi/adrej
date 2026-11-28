"""Short Arabic titles for the requirements (at most SHORT_TITLE_MAX_WORDS words), shown in the gaps list and the PDF.

A short title only summarizes the requirement, so it is the same for every company: it is written ONCE per
requirement by scripts/build_short_titles.py (LLM, checked) into data/short_titles.json, never per analysis, and
never by the evaluation prompt. Each assessment stores the title it was given (assessment_results.short_title_ar),
so a later change to the file never changes an analysis that stored one; only an assessment saved before short
titles existed (no stored title) reads the file's current title.

Fallback order (AssessmentResult.short_title): the title stored on the result; when it is missing, empty or too
long (an assessment saved before short titles existed), the requirement's title in data/short_titles.json; when
that is missing too, display_title() shows the beginning of the regulation text followed by "…". The full
regulation text always stays in the details.
"""

import json
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent.parent / "data"
SHORT_TITLES_PATH = DATA / "short_titles.json"
SHORT_TITLE_MAX_WORDS = 8
ELLIPSIS = "…"


def word_count(text: str) -> int:
    return len(text.split())


def is_valid_short_title(text: str | None) -> bool:
    return bool(text and text.strip()) and word_count(text) <= SHORT_TITLE_MAX_WORDS


@lru_cache(maxsize=1)
def _titles() -> dict[str, str]:
    if not SHORT_TITLES_PATH.exists():
        return {}
    return json.loads(SHORT_TITLES_PATH.read_text(encoding="utf-8")).get("items", {})


def short_title_for(checklist_id: str) -> str | None:
    """The checked short title of a requirement from data/short_titles.json, or None (then the fallback is shown)."""
    title = _titles().get(checklist_id)
    return title.strip() if is_valid_short_title(title) else None


def fallback_title(regulation_text: str | None, checklist_id: str) -> str:
    """The first SHORT_TITLE_MAX_WORDS words of the regulation text, then "…" (the whole text if it is that short)."""
    words = (regulation_text or "").split()
    if not words:
        return checklist_id
    if len(words) <= SHORT_TITLE_MAX_WORDS:
        return " ".join(words)
    return " ".join(words[:SHORT_TITLE_MAX_WORDS]) + ELLIPSIS


def display_title(stored: str | None, regulation_text: str | None, checklist_id: str) -> str:
    """The stored short title when it is valid, otherwise the fallback."""
    return stored.strip() if is_valid_short_title(stored) else fallback_title(regulation_text, checklist_id)
