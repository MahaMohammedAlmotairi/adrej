"""Tests for scripts/compare_with_key.py (run from backend/: python -m pytest)."""

from app.models import Assessment, AssessmentElement, AssessmentResult, Company, Requirement
from scripts.compare_with_key import compare

CASES = [
    {"test_id": "H1", "checklist_id": "CG-01", "expected_status": "Met", "expected_elements": {"16(2)": ["covered"]}},
    {"test_id": "H2", "checklist_id": "CG-02", "expected_status": "Not Met", "expected_elements": "{'16(3)': ['violated']}"},
]


def element(eid, verdict):
    return AssessmentElement(element_id=eid, text="x", verdict=verdict, model_verdict=verdict)


def test_compare_counts_right_statuses_missed_and_invented_gaps(db_factory):
    with db_factory() as db:
        db.add_all([Requirement(checklist_id="CG-01", evaluated_by="MODEL"), Requirement(checklist_id="CG-02", evaluated_by="MODEL"),
                    Requirement(checklist_id="CHK-093", evaluated_by="DOC")])
        company = Company(name="x")
        db.add(company)
        db.flush()
        assessment = Assessment(company_id=company.id, status="completed", results=[
            AssessmentResult(checklist_id="CG-01", status="Met", elements=[element("16(2)", "missing")]),
            AssessmentResult(checklist_id="CG-02", status="Met", elements=[element("16(3)", "covered")]),
            AssessmentResult(checklist_id="CHK-093", status="Met"),
        ])
        db.add(assessment)
        db.commit()

        rows, by_code = compare(assessment, CASES)

    assert [(r["right"], r["missed"], r["invented"]) for r in rows] == [(True, [], ["16(2)"]), (False, ["16(3)"], [])]
    assert [r.checklist_id for r in by_code] == ["CHK-093"]
