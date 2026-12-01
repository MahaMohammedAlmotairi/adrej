"""Tests for the report summary (run from backend/: python -m pytest)."""

from app.models import Assessment, AssessmentResult, Requirement
from app.services.report import format_number, summary_for


def result(checklist_id, group, status, critical=False):
    requirement = Requirement(checklist_id=checklist_id, evaluated_by="MODEL", score_group=group, is_critical=critical)
    return AssessmentResult(checklist_id=checklist_id, requirement=requirement, status=status)


def test_summary_names_the_critical_item_that_caps_the_level():
    assessment = Assessment(status="completed", overall_score=85.7, readiness_level="Low", results=[
        result("CHK-047", "ELIGIBILITY", "Met", critical=True),
        result("CHK-048", "ELIGIBILITY", "Insufficient Evidence", critical=True),
        result("CG-01", "DOCS_GOVERNANCE", "Met"),
    ])

    summary = summary_for(assessment)

    assert summary.startswith("درجة الجاهزية 85.7% بمستوى منخفض.")
    assert "المستوى محدود بـ«منخفض» لأن الشرط الحرج CHK-048 حالته «لا توجد أدلة كافية»، فتأكد من رفع المستند الصحيح." in summary
    assert "شروط لم تُقيَّم" not in summary


def test_scores_are_shown_as_stored_with_at_most_one_decimal():
    assert format_number(80.9) == "80.9"
    assert format_number(81.0) == "81"
    assert format_number(79.6) == "79.6"
    assert format_number(0.0) == "0"
    assert format_number(100.0) == "100"


def test_summary_shows_the_stored_score_not_rounded():
    assessment = Assessment(status="completed", overall_score=79.6, readiness_level="Medium", results=[
        result("CG-01", "DOCS_GOVERNANCE", "Met"),
    ])

    assert summary_for(assessment).startswith("درجة الجاهزية 79.6% بمستوى متوسط.")
    assert summary_for(assessment, "en").startswith("Readiness score 79.6%, Medium level.")
