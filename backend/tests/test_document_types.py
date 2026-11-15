"""Tests for GET /document-types (run from backend/: python -m pytest)."""

from app.models import Requirement


def test_document_types_describe_what_depends_on_them(client, db_factory):
    with db_factory() as db:
        db.add_all([
            Requirement(checklist_id="CHK-047", evaluated_by="MODEL", evidence_document="financial_statements", is_critical=True),
            Requirement(checklist_id="CHK-049", evaluated_by="MODEL", evidence_document="financial_statements"),
            Requirement(checklist_id="CHK-093", evaluated_by="DOC", evidence_document="commercial_registration"),
            Requirement(checklist_id="CHK-057", evaluated_by="INFO", evidence_document="advisor_documents"),
            Requirement(checklist_id="CHK-001", evaluated_by="INFO", evidence_document="none"),
            Requirement(checklist_id="LR-01", evaluated_by="CODE", evidence_document="company_profile"),
        ])
        db.commit()

    types = {t["code"]: t for t in client.get("/document-types").json()}

    assert list(types) == ["financial_statements", "advisor_documents", "commercial_registration"]
    assert types["financial_statements"] == {
        "code": "financial_statements",
        "name_ar": "القوائم المالية",
        "description_ar": "القوائم المدققة لآخر 3 سنوات + تقارير المدقق + القوائم الأولية + إقرار رأس المال العامل",
        "icon": "📊",
        "display_order": 1,
        "condition_count": 2,
        "critical_count": 1,
        "required": True,
        "after_advisors": False,
        "allow_multiple": True,
    }
    assert types["commercial_registration"]["required"] is False
    assert types["advisor_documents"]["after_advisors"] is True
