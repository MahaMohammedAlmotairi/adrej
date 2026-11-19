"""Terms of use and privacy policy consent (run from backend/: python -m pytest).

Uploading documents, saving the readiness answers and starting an analysis need the
current policy version accepted; reading and deleting do not.
"""

from datetime import datetime, timedelta, timezone

import pymupdf
import pytest
from sqlalchemy import create_engine, inspect, select, text

from app import policy
from app.auth_models import PolicyAcceptance, User
from app.database import init_db
from app.models import Company, Document, Requirement
from app.services import storage
from app.services.auth import create_session, hash_password

COMPLETE = {
    "legal_form": "LLC",
    "market": "Main",
    "has_employee_share_plan": False,
    "has_material_restructuring": False,
    "has_government_approvals": False,
}


def make_pdf(text_: str) -> bytes:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), text_)
    return doc.tobytes()


@pytest.fixture
def user_without_consent(client, db_factory, tmp_path, monkeypatch):
    """A signed-in user of a complete company who has not accepted any policy version."""
    monkeypatch.setattr(storage, "UPLOAD_DIR", tmp_path)
    with db_factory() as db:
        db.add(Requirement(checklist_id="CHK-001", evaluated_by="DOC", evidence_document="financial_statements"))
        company = Company(name="شركة الاختبار", **COMPLETE)
        db.add(company)
        db.flush()
        user = User(email="consent@example.com", password_hash=hash_password("x" * 8), company_id=company.id, is_active=True)
        db.add(user)
        db.flush()
        token, _ = create_session(db, user)
        db.commit()
        ids = {"company_id": company.id, "user_id": user.id}
    client.headers["Authorization"] = f"Bearer {token}"
    return ids


def upload(client, company_id):
    return client.post(
        f"/companies/{company_id}/documents",
        data={"document_type": "financial_statements"},
        files=[("file", ("fs.pdf", make_pdf("Audited financial statements"), "application/pdf"))],
    )


def accept(client, version=None):
    version = version or client.get("/auth/me").json()["user"]["current_policy_version"]
    return client.post("/auth/accept-policy", json={"policy_version": version})


def assert_not_accepted(response):
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "policy_not_accepted"
    assert response.json()["detail"]["current_policy_version"] == policy.CURRENT_POLICY_VERSION


# (1) Without consent, the backend refuses what sends company data in or to the AI model.

def test_upload_without_consent_is_refused_and_nothing_is_saved(client, db_factory, user_without_consent):
    assert_not_accepted(upload(client, user_without_consent["company_id"]))
    with db_factory() as db:
        assert db.scalars(select(Document)).all() == []


def test_analysis_without_consent_is_refused(client, user_without_consent):
    assert_not_accepted(client.post("/assessments"))
    assert client.get("/assessments").json() == []


def test_saving_the_answers_without_consent_is_refused(client, user_without_consent):
    assert_not_accepted(client.put("/profile", json=COMPLETE))


def test_reading_and_deleting_stay_open_without_consent(client, db_factory, user_without_consent):
    company_id = user_without_consent["company_id"]
    with db_factory() as db:
        document = Document(company_id=company_id, document_type="financial_statements",
                            original_name="old.pdf", file_path="does-not-exist.pdf", extracted_text="x")
        db.add(document)
        db.commit()
        document_id = document.id

    assert client.get("/auth/me").status_code == 200
    assert client.get("/profile").status_code == 200
    assert client.get("/assessments").status_code == 200
    assert client.get(f"/companies/{company_id}/documents").status_code == 200
    assert client.delete(f"/companies/{company_id}/documents/{document_id}").status_code == 204


def test_after_accepting_upload_and_analysis_are_allowed(client, user_without_consent):
    assert accept(client).status_code == 200
    assert upload(client, user_without_consent["company_id"]).status_code == 201
    assert client.post("/assessments").status_code == 202


# (2) Consent is saved with the version and the time.

def test_me_reports_no_consent_for_a_new_user(client, user_without_consent):
    user = client.get("/auth/me").json()["user"]
    assert user["policy_accepted"] is False
    assert user["policy_accepted_at"] is None
    assert user["current_policy_version"] == policy.CURRENT_POLICY_VERSION


def test_consent_is_saved_with_version_and_time(client, db_factory, user_without_consent):
    before = datetime.now(timezone.utc)
    response = accept(client)
    after = datetime.now(timezone.utc)

    assert response.status_code == 200
    assert response.json()["user"]["policy_accepted"] is True
    with db_factory() as db:
        rows = db.scalars(select(PolicyAcceptance)).all()
    assert len(rows) == 1
    assert rows[0].user_id == user_without_consent["user_id"]
    assert rows[0].policy_version == policy.CURRENT_POLICY_VERSION
    assert before - timedelta(seconds=1) <= rows[0].accepted_at <= after + timedelta(seconds=1)
    me = client.get("/auth/me").json()["user"]
    assert me["policy_accepted"] is True
    assert datetime.fromisoformat(me["policy_accepted_at"]) == rows[0].accepted_at


def test_accepting_twice_keeps_one_row(client, db_factory, user_without_consent):
    accept(client)
    accept(client)
    with db_factory() as db:
        assert len(db.scalars(select(PolicyAcceptance)).all()) == 1


def test_a_version_other_than_the_current_one_is_refused(client, db_factory, user_without_consent):
    response = accept(client, version="2000-01-01")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "policy_version_mismatch"
    assert response.json()["detail"]["current_policy_version"] == policy.CURRENT_POLICY_VERSION
    with db_factory() as db:
        assert db.scalars(select(PolicyAcceptance)).all() == []


def test_accepting_requires_a_session(client):
    assert client.post("/auth/accept-policy", json={"policy_version": policy.CURRENT_POLICY_VERSION}).status_code == 401


# (3) A new policy version resets the status for everyone, and every acceptance is kept.

def test_new_version_resets_consent_and_keeps_the_old_acceptance(client, db_factory, user_without_consent, monkeypatch):
    accept(client)
    old_version = policy.CURRENT_POLICY_VERSION
    monkeypatch.setattr(policy, "CURRENT_POLICY_VERSION", "2099-01-01")

    user = client.get("/auth/me").json()["user"]
    assert user["policy_accepted"] is False
    assert user["policy_accepted_at"] is None
    assert user["current_policy_version"] == "2099-01-01"
    assert_not_accepted(upload(client, user_without_consent["company_id"]))
    assert_not_accepted(client.post("/assessments"))
    assert_not_accepted(client.put("/profile", json=COMPLETE))

    assert accept(client).status_code == 200
    with db_factory() as db:
        versions = [row.policy_version for row in db.scalars(select(PolicyAcceptance).order_by(PolicyAcceptance.id))]
    assert versions == [old_version, "2099-01-01"]
    assert client.get("/auth/me").json()["user"]["policy_accepted"] is True


# Migration: an existing adrej.db gets the new table, and its rows are kept.

def test_existing_database_gets_the_policy_acceptances_table(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    init_db(bind=engine)
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE policy_acceptances"))  # as in a database made before this change
        conn.execute(text("INSERT INTO companies (id, name, created_at) VALUES (1, 'Old Co', '2026-01-01')"))
        conn.execute(text(
            "INSERT INTO users (id, email, password_hash, company_id, is_active, created_at) "
            "VALUES (1, 'old@example.com', 'x', 1, 1, '2026-01-01')"
        ))
    assert not inspect(engine).has_table("policy_acceptances")

    init_db(bind=engine)
    init_db(bind=engine)  # second run is a no-op

    inspector = inspect(engine)
    assert inspector.has_table("policy_acceptances")
    assert {c["name"] for c in inspector.get_columns("policy_acceptances")} == {
        "id", "user_id", "policy_version", "accepted_at"
    }
    with engine.connect() as conn:
        assert conn.execute(text("SELECT email FROM users")).all() == [("old@example.com",)]
        assert conn.execute(text("SELECT COUNT(*) FROM policy_acceptances")).scalar() == 0
    engine.dispose()
