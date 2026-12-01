import pymupdf
import pytest

from app import policy
from app.auth_models import PolicyAcceptance, User
from app.models import Company, Document, Requirement
from app.services import storage
from app.services.auth import create_session, hash_password
from app.services.documents import MAX_FILES_PER_UPLOAD

DOC_TYPE = "financial_statements"


def make_pdf(text: str) -> bytes:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), text)
    return doc.tobytes()


def signed_in_company(db_factory, email: str) -> tuple[int, str]:
    """A company with a signed-in user; returns the company id and the user's bearer token."""
    with db_factory() as db:
        company = Company(name="Test Co")
        db.add(company)
        db.flush()
        user = User(email=email, password_hash=hash_password("x" * 8), company_id=company.id, is_active=True)
        db.add(user)
        # Shared helper: the user has accepted the current policy (tests/test_policy_consent.py covers the rest).
        db.add(PolicyAcceptance(user=user, policy_version=policy.CURRENT_POLICY_VERSION))
        db.flush()
        token, _ = create_session(db, user)
        db.commit()
        return company.id, token


@pytest.fixture
def company_id(client, db_factory, tmp_path, monkeypatch):
    """The signed-in user's company and an allowed document type; files are written to a temp folder."""
    monkeypatch.setattr(storage, "UPLOAD_DIR", tmp_path)
    with db_factory() as db:
        db.add(Requirement(checklist_id="CHK-001", evaluated_by="DOC", evidence_document=DOC_TYPE))
        db.commit()
    company_id, token = signed_in_company(db_factory, "owner@example.com")
    client.headers["Authorization"] = f"Bearer {token}"
    return company_id


def upload(client, company_id, files):
    return client.post(
        f"/companies/{company_id}/documents",
        data={"document_type": DOC_TYPE},
        files=[("file", (name, content, "application/pdf")) for name, content in files],
    )


def stored(db_factory, tmp_path):
    with db_factory() as db:
        rows = db.query(Document).count()
    return rows, [p for p in tmp_path.rglob("*") if p.is_file()]  # stored encrypted as .pdf.enc


def test_several_files_in_one_request_are_all_saved(client, company_id, db_factory, tmp_path):
    response = upload(client, company_id, [("a.pdf", make_pdf("Annual report 2023")), ("b.pdf", make_pdf("Annual report 2024"))])

    assert response.status_code == 201
    assert [d["original_name"] for d in response.json()] == ["a.pdf", "b.pdf"]
    rows, files = stored(db_factory, tmp_path)
    assert rows == 2 and len(files) == 2


def test_single_file_still_works(client, company_id):
    response = upload(client, company_id, [("only.pdf", make_pdf("Board resolution"))])

    assert response.status_code == 201
    assert len(response.json()) == 1


def test_file_over_50_mb_is_rejected_by_name_and_nothing_is_kept(client, company_id, db_factory, tmp_path):
    assert storage.MAX_UPLOAD_MB == 50
    too_big = b"%PDF-" + b"0" * (50 * 1024 * 1024)  # one byte over 50 MB with the header

    response = upload(client, company_id, [("ok.pdf", make_pdf("fine")), ("huge.pdf", too_big)])

    assert response.status_code == 413
    assert "huge.pdf" in response.json()["detail"]
    assert "50 MB" in response.json()["detail"]
    assert stored(db_factory, tmp_path) == (0, [])  # the valid file was not kept either


def test_invalid_file_is_named_and_nothing_is_kept(client, company_id, db_factory, tmp_path):
    response = upload(client, company_id, [("ok.pdf", make_pdf("fine")), ("notes.pdf", b"not really a pdf")])

    assert response.status_code == 400
    assert "notes.pdf" in response.json()["detail"]
    assert stored(db_factory, tmp_path) == (0, [])


def test_empty_file_is_named_and_nothing_is_kept(client, company_id, db_factory, tmp_path):
    response = upload(client, company_id, [("ok.pdf", make_pdf("fine")), ("empty.pdf", b"")])

    assert response.status_code == 400
    assert "empty.pdf" in response.json()["detail"]
    assert stored(db_factory, tmp_path) == (0, [])


def test_broken_pdf_is_named_and_nothing_is_kept(client, company_id, db_factory, tmp_path):
    # Starts like a PDF, so it passes the %PDF- check, but PyMuPDF cannot open it (extractor.py).
    response = upload(client, company_id, [("ok.pdf", make_pdf("fine")), ("broken.pdf", b"%PDF-1.7 broken")])

    assert response.status_code == 400
    assert "broken.pdf" in response.json()["detail"]
    assert "Could not read the PDF" in response.json()["detail"]
    assert stored(db_factory, tmp_path) == (0, [])


def test_too_many_files_is_rejected(client, company_id, db_factory, tmp_path):
    files = [(f"{i}.pdf", make_pdf(str(i))) for i in range(MAX_FILES_PER_UPLOAD + 1)]

    response = upload(client, company_id, files)

    assert response.status_code == 400
    assert stored(db_factory, tmp_path) == (0, [])


def test_upload_requires_a_session(client, company_id):
    del client.headers["Authorization"]

    assert upload(client, company_id, [("a.pdf", make_pdf("x"))]).status_code == 401


def test_another_companys_documents_are_not_found(client, company_id, db_factory, tmp_path):
    other_id, _ = signed_in_company(db_factory, "other@example.com")

    assert upload(client, other_id, [("a.pdf", make_pdf("x"))]).status_code == 404
    assert client.get(f"/companies/{other_id}/documents").status_code == 404
    rows, files = stored(db_factory, tmp_path)
    assert rows == 0 and files == []


@pytest.mark.parametrize("after_advisors_type", ["advisor_documents", "prospectus", "underwriting_agreements"])
def test_after_advisor_types_are_not_listed_and_their_upload_is_refused(
    client, company_id, db_factory, tmp_path, after_advisors_type
):
    """A type only INFO rows use (the stage after the advisors, shown as next steps) is not uploadable."""
    with db_factory() as db:
        db.add(Requirement(checklist_id="ADV-1", evaluated_by="INFO", required_at="WITH_ADVISORS",
                           evidence_document=after_advisors_type))
        db.commit()

    assert [t["code"] for t in client.get("/document-types").json()] == [DOC_TYPE]

    response = client.post(
        f"/companies/{company_id}/documents",
        data={"document_type": after_advisors_type},
        files=[("file", ("x.pdf", make_pdf("Advisor letter"), "application/pdf"))],
    )
    assert response.status_code == 422
    assert after_advisors_type in response.json()["detail"]
    assert stored(db_factory, tmp_path) == (0, [])
