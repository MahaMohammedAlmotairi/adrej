"""Tests for running and reading readiness assessments (run from backend/: python -m pytest)."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app import policy
from app.auth_models import PolicyAcceptance, User
from app.models import Assessment, Company, Document, Requirement
from app.services.assessment import PENDING_AI, fail_unfinished_assessments
from app.services.auth import create_session, hash_password

COMPLETE = {
    "legal_form": "LLC",
    "market": "Main",
    "expected_market_value": 250_000_000,
    "public_ownership_percentage": 35,
    "has_employee_share_plan": False,
    "has_material_restructuring": False,
    "has_government_approvals": False,
}


def make_requirements() -> list[Requirement]:
    """One requirement of each kind the assessment handles."""
    return [
        Requirement(
            checklist_id="LR-01", evaluated_by="CODE", score_group="ELIGIBILITY", profile_field="expected_market_value",
            condition_text="Market value of at least SR 300 million", source_article_2026="Art. 7(f)",
            operator="greater_than_or_equal", expected_value=300_000_000,
            default_gap="Below SR 300 million.", default_recommendation="Review the valuation.",
        ),
        Requirement(
            checklist_id="DOC-CR", evaluated_by="DOC", score_group="DOCS_GOVERNANCE",
            evidence_document="commercial_registration",
        ),
        Requirement(
            checklist_id="DOC-AOA", evaluated_by="DOC", score_group="DOCS_GOVERNANCE",
            evidence_document="articles_of_association",
        ),
        Requirement(checklist_id="MODEL-FS", evaluated_by="MODEL", evidence_document="financial_statements"),
        Requirement(checklist_id="MODEL-ESP", evaluated_by="MODEL", applies_if="has_employee_share_plan"),
        Requirement(checklist_id="INFO-1", evaluated_by="INFO"),
        Requirement(checklist_id="ADV-1", evaluated_by="INFO", required_at="WITH_ADVISORS",
                    condition_text="Appoint a financial advisor", source_article_2026="Article 27",
                    evidence_document="advisor_documents"),
    ]


def sign_in(db_factory, **profile) -> dict[str, str]:
    """Headers for a signed-in user whose company has the given profile answers."""
    with db_factory() as db:
        db.add_all(make_requirements())
        company = Company(name="شركة النخبة", **profile)
        db.add(company)
        db.flush()
        db.add(Document(company_id=company.id, document_type="commercial_registration",
                        original_name="cr.pdf", file_path="cr.pdf", extracted_text="CR"))
        user = User(email="raghad@example.com", password_hash=hash_password("x" * 8), company_id=company.id, is_active=True)
        db.add(user)
        # Shared helper: the user has accepted the current policy (tests/test_policy_consent.py covers the rest).
        db.add(PolicyAcceptance(user=user, policy_version=policy.CURRENT_POLICY_VERSION))
        db.flush()
        token, _ = create_session(db, user)
        db.commit()
    return {"Authorization": f"Bearer {token}"}


def sign_in_other_company(db_factory) -> dict[str, str]:
    """Headers for a user of a second, complete company (the requirements already exist)."""
    with db_factory() as db:
        company = Company(name="شركة أخرى", **COMPLETE)
        db.add(company)
        db.flush()
        user = User(email="other@example.com", password_hash=hash_password("x" * 8), company_id=company.id, is_active=True)
        db.add(user)
        # Shared helper: the user has accepted the current policy (tests/test_policy_consent.py covers the rest).
        db.add(PolicyAcceptance(user=user, policy_version=policy.CURRENT_POLICY_VERSION))
        db.flush()
        token, _ = create_session(db, user)
        db.commit()
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth(db_factory):
    return sign_in(db_factory, **COMPLETE)


def statuses(body) -> dict[str, str]:
    return {result["checklist_id"]: result["status"] for result in body["results"]}


def assess(client, auth) -> dict:
    """Start an assessment and read it back. The test client runs the background task before returning."""
    created = client.post("/assessments", headers=auth)
    assert created.status_code == 202
    return client.get(f"/assessments/{created.json()['id']}", headers=auth).json()


def test_assessment_requires_a_session(client):
    assert client.post("/assessments").status_code == 401


def test_incomplete_profile_is_refused_with_missing_fields(client, db_factory):
    auth = sign_in(db_factory)

    response = client.post("/assessments", headers=auth)

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "company_incomplete"
    assert "legal_form" in response.json()["detail"]["missing_fields"]


def test_assessment_answers_at_once_and_completes_in_the_background(client, auth):
    created = client.post("/assessments", headers=auth)

    assert created.status_code == 202
    assert created.json()["status"] == "in_progress"
    assert created.json()["results"] == []
    assert assess(client, auth)["status"] == "completed"


def test_assessment_evaluates_rules_and_leaves_model_items_pending(client, auth):
    assert statuses(assess(client, auth)) == {
        "DOC-AOA": "Insufficient Evidence",
        "DOC-CR": "Met",
        "LR-01": "Not Met",
        "MODEL-ESP": "Not Applicable",
        "MODEL-FS": PENDING_AI,
    }


def test_not_met_result_keeps_gap_and_recommendation(client, auth):
    body = assess(client, auth)

    market_value = next(r for r in body["results"] if r["checklist_id"] == "LR-01")
    assert market_value["gap"] == "Below SR 300 million."
    assert market_value["recommendation"] == "Review the valuation."
    assert market_value["evidence"] == "Company input: expected market value = 250,000,000"


def test_assessment_is_scored(client, auth):
    body = assess(client, auth)

    # ELIGIBILITY: LR-01 Not Met -> 0. DOCS_GOVERNANCE: DOC-CR Met, DOC-AOA Insufficient -> 50.
    assert body["overall_score"] == round(50 * 25 / 60, 1)
    assert body["readiness_level"] == "Low"
    assert body["capped_by_critical_item"] is False
    assert body["critical_items"] == []
    assert {g["group"]: g["score"] for g in body["groups"]} == {
        "ELIGIBILITY": 0.0,
        "DOCS_GOVERNANCE": 50.0,
        "POST_LISTING": None,
        "SUBMISSION": None,
    }


def test_saved_assessment_can_be_read_again(client, auth):
    first = assess(client, auth)

    again = client.get(f"/assessments/{first['id']}", headers=auth)

    assert again.status_code == 200
    assert again.json() == first


def test_failed_evaluation_marks_the_assessment_failed(client, auth, monkeypatch):
    def broken(*args):
        raise SQLAlchemyError("database gone")

    monkeypatch.setattr("app.services.assessment.evaluate_rule", broken)

    assert assess(client, auth)["status"] == "failed"


def test_unexpected_error_still_marks_the_assessment_failed(client, auth, monkeypatch):
    def bug(*args):
        raise TypeError("a bug in the code")

    monkeypatch.setattr("app.services.assessment.evaluate_rule", bug)

    with pytest.raises(TypeError):
        client.post("/assessments", headers=auth)
    listed = client.get("/assessments", headers=auth).json()
    assert listed[0]["status"] == "failed"


def test_second_assessment_is_refused_while_one_is_in_progress(client, db_factory, auth):
    with db_factory() as db:
        db.add(Assessment(company_id=1, status="in_progress"))
        db.commit()

    response = client.post("/assessments", headers=auth)

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "assessment_in_progress"
    assert response.json()["detail"]["assessment_id"] == 1


def test_unfinished_assessments_are_failed_at_startup(db_factory):
    with db_factory() as db:
        db.add_all([Assessment(company_id=1, status="in_progress"), Assessment(company_id=1, status="completed")])
        db.commit()

        assert fail_unfinished_assessments(db) == 1
        assert [a.status for a in db.scalars(select(Assessment).order_by(Assessment.id))] == ["failed", "completed"]


def test_results_carry_the_requirement_and_the_severity(client, auth):
    results = {r["checklist_id"]: r for r in assess(client, auth)["results"]}

    market_value = results["LR-01"]
    assert market_value["title"] == "Market value of at least SR 300 million"
    assert market_value["reference"] == "Listing Rules Art. 7(f)"
    assert market_value["score_group"] == "ELIGIBILITY"
    assert market_value["is_critical"] is False
    assert {cid: r["severity"] for cid, r in results.items()} == {
        "DOC-AOA": "medium",
        "DOC-CR": None,
        "LR-01": "high",
        "MODEL-ESP": None,
        "MODEL-FS": None,
    }


def test_assessments_are_listed_newest_first(client, auth, db_factory):
    first = assess(client, auth)
    second = assess(client, auth)
    other = sign_in_other_company(db_factory)
    assess(client, other)

    listed = client.get("/assessments", headers=auth).json()

    assert [a["id"] for a in listed] == [second["id"], first["id"]]
    assert listed[0] == {key: second[key] for key in ("id", "created_at", "status", "overall_score", "readiness_level")}


def test_listing_requires_a_session(client):
    assert client.get("/assessments").status_code == 401


def test_report_has_a_summary_written_from_the_results(client, auth):
    body = assess(client, auth)

    assert body["summary"] == (
        "درجة الجاهزية 20.8% بمستوى منخفض. "
        "الشروط المقيّمة: 3. المستوفاة: 1، والمستوفاة جزئيًا: 0، وغير المستوفاة: 1، والتي لا توجد لها أدلة كافية: 1. "
        "أعلى المحاور: المستندات النظامية والحوكمة (50%)، وأدناها: الأهلية (0%). "
        "الفجوات عالية الأهمية: 1، وتُعالج أولًا. "
        "شروط لم تُقيَّم بعد ولم تدخل في الدرجة: 1."
    )


def test_summary_is_empty_while_in_progress(client, auth):
    assert client.post("/assessments", headers=auth).json()["summary"] is None


def test_report_keeps_the_documents_the_assessment_was_run_on(client, auth, db_factory):
    first = assess(client, auth)
    with db_factory() as db:
        db.add(Document(company_id=1, document_type="articles_of_association",
                        original_name="aoa.pdf", file_path="aoa.pdf"))
        db.commit()

    again = client.get(f"/assessments/{first['id']}", headers=auth).json()

    assert again["documents"] == [
        {"document_type": "commercial_registration", "original_name": "cr.pdf", "page_count": 0},
    ]
    assert len(assess(client, auth)["documents"]) == 2


def test_report_lists_the_steps_after_hiring_advisors(client, auth):
    body = assess(client, auth)

    assert body["next_steps"] == [{
        "checklist_id": "ADV-1",
        "title": "Appoint a financial advisor",
        "title_ar": None,
        "reference": "ROSCO Article 27",
        "evidence_document": "advisor_documents",
    }]
    assert "ADV-1" not in statuses(body)


def test_next_step_has_its_arabic_title_when_translated(client, auth, monkeypatch):
    from app.ai import arabic

    monkeypatch.setattr(arabic, "fixed_texts", lambda: {"items": {
        "ADV-1": {"en": "Appoint a financial advisor", "ar": "تعيين مستشار مالي"}}, "elements": {}})

    step = assess(client, auth)["next_steps"][0]

    assert step["title_ar"] == "تعيين مستشار مالي"
    assert step["title"] == "Appoint a financial advisor"


def test_unknown_assessment_is_not_found(client, auth):
    response = client.get("/assessments/999", headers=auth)

    assert response.status_code == 404


def test_no_company_can_be_created_without_registering(client, db_factory):
    """Companies are created only by POST /auth/register; there is no open POST /companies."""
    response = client.post("/companies", json={"name": "شركة وهمية"})

    assert response.status_code in (404, 405)
    with db_factory() as db:
        assert db.scalars(select(Company)).all() == []
