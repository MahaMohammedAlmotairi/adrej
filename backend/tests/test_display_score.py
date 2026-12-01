"""Assessments saved before whole-number scores (2026-12-01) stored one decimal: they are shown rounded half up,
with their stored level, and the database is not changed (run from backend/: python -m pytest)."""

import pytest

from app.models import Assessment, Company
from app.services.report_pdf import build_report_html
from tests.test_document_upload import signed_in_company
from tests.test_report_pdf import NOW, make_assessment, section


def old_assessment(db, company_id: int, stored_score: float, stored_level: str) -> int:
    """A completed assessment as the code before 2026-12-01 saved it: one decimal, and its level at that time."""
    assessment = db.get(Assessment, make_assessment(db, company_id))
    assessment.overall_score, assessment.readiness_level = stored_score, stored_level
    db.commit()
    return assessment.id


@pytest.mark.parametrize(
    "stored_score, stored_level, shown",
    [
        (80.9, "High", 81),
        # 79.5 is shown as 80, but the level it was issued with is kept (never recomputed on read).
        (79.5, "Medium", 80),
    ],
)
def test_old_one_decimal_score_is_shown_rounded_with_its_stored_level(
    client, db_factory, stored_score, stored_level, shown
):
    company_id, token = signed_in_company(db_factory, "owner@example.com")
    with db_factory() as db:
        assessment_id = old_assessment(db, company_id, stored_score, stored_level)
    headers = {"Authorization": f"Bearer {token}"}

    body = client.get(f"/assessments/{assessment_id}", headers=headers).json()
    assert body["overall_score"] == shown and isinstance(body["overall_score"], int)
    assert body["readiness_level"] == stored_level
    assert body["summary"].startswith(f"درجة الجاهزية {shown}% ")
    assert body["summary_en"].startswith(f"Readiness score {shown}%, {stored_level} level.")

    [listed] = client.get("/assessments", headers=headers).json()  # the history list shows the same number
    assert (listed["overall_score"], listed["readiness_level"]) == (shown, stored_level)

    with db_factory() as db:
        assessment = db.get(Assessment, assessment_id)
        company = db.get(Company, company_id)
        summary = section(build_report_html(assessment, company.name, now=NOW), "1. الملخص التنفيذي")
        assert f"{shown}%" in summary and f"{stored_score:g}%" not in summary  # the PDF too
        # The database still holds what was saved.
        assert (assessment.overall_score, assessment.readiness_level) == (stored_score, stored_level)


@pytest.mark.parametrize(
    "stored, shown",
    [(80.9, 81), (79.5, 80), (79.4, 79), (49.5, 50), (81.0, 81), (0.0, 0), (100.0, 100), (None, None)],
)
def test_display_score_rounds_the_stored_value_half_up(stored, shown):
    assert Assessment(overall_score=stored).display_score == shown
