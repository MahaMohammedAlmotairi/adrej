"""Checks on the checklist Excel the import script reads (run from backend/: python -m pytest)."""

import pytest

from app.models import Company
from scripts.import_checklist import EXPECTED_COUNT, load_rows


@pytest.fixture(scope="module")
def rows():
    return load_rows()


def test_checklist_has_the_expected_number_of_items(rows):
    assert len(rows) == EXPECTED_COUNT


def test_every_model_item_has_regulation_text(rows):
    missing = [r["checklist_id"] for r in rows if r["evaluated_by"] == "MODEL" and not r["regulation_text"]]
    assert missing == []


def test_every_profile_field_named_in_the_checklist_exists(rows):
    """applies_if and CODE fields must be real company profile fields, or the assessment fails."""
    named = {r["applies_if"] for r in rows if r["evaluated_by"] != "INFO"}
    named |= {r["profile_field"] for r in rows if r["evaluated_by"] == "CODE"}
    unknown = sorted(name for name in named - {None} if not hasattr(Company, name))
    assert unknown == []
