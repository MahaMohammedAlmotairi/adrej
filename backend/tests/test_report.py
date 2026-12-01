"""Tests for the report summary (run from backend/: python -m pytest)."""

from app.models import Assessment, AssessmentResult, Requirement
from app.services.report import summary_for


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

    assert summary.startswith("درجة الجاهزية 86% بمستوى منخفض.")  # a stored 85.7 is shown rounded half up
    assert "المستوى محدود بـ«منخفض» لأن الشرط الحرج CHK-048 حالته «لا توجد أدلة كافية»، فتأكد من رفع المستند الصحيح." in summary
    assert "شروط لم تُقيَّم" not in summary
