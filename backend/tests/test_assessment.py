"""Tests for running and reading readiness assessments (run from backend/: python -m pytest)."""

import pytest

from app.auth_models import User
from app.models import Company, Document, Requirement
from app.services.assessment import PENDING_AI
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
        db.flush()
        token, _ = create_session(db, user)
        db.commit()
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth(db_factory):
    return sign_in(db_factory, **COMPLETE)


def statuses(body) -> dict[str, str]:
    return {result["checklist_id"]: result["status"] for result in body["results"]}


def test_assessment_requires_a_session(client):
    assert client.post("/assessments").status_code == 401


def test_incomplete_profile_is_refused_with_missing_fields(client, db_factory):
    auth = sign_in(db_factory)

    response = client.post("/assessments", headers=auth)

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "company_incomplete"
    assert "legal_form" in response.json()["detail"]["missing_fields"]


def test_assessment_evaluates_rules_and_leaves_model_items_pending(client, auth):
    response = client.post("/assessments", headers=auth)

    assert response.status_code == 201
    assert statuses(response.json()) == {
        "DOC-AOA": "Insufficient Evidence",
        "DOC-CR": "Met",
        "LR-01": "Not Met",
        "MODEL-ESP": "Not Applicable",
        "MODEL-FS": PENDING_AI,
    }


def test_not_met_result_keeps_gap_and_recommendation(client, auth):
    body = client.post("/assessments", headers=auth).json()

    market_value = next(r for r in body["results"] if r["checklist_id"] == "LR-01")
    assert market_value["gap"] == "Below SR 300 million."
    assert market_value["recommendation"] == "Review the valuation."
    assert market_value["evidence"] == "Company input: expected market value = 250,000,000"


def test_assessment_is_scored(client, auth):
    body = client.post("/assessments", headers=auth).json()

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
    created = client.post("/assessments", headers=auth).json()

    response = client.get(f"/assessments/{created['id']}", headers=auth)

    assert response.status_code == 200
    assert statuses(response.json()) == statuses(created)
    assert response.json()["groups"] == created["groups"]


def test_unknown_assessment_is_not_found(client, auth):
    response = client.get("/assessments/999", headers=auth)

    assert response.status_code == 404
