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
    detail = response.json()["detail"]
    assert detail["code"] == "file_too_large"
    assert detail["file_name"] == "huge.pdf"
    assert detail["max_mb"] == 50 and "50 MB" in detail["message"]
    assert stored(db_factory, tmp_path) == (0, [])  # the valid file was not kept either


def test_invalid_file_is_named_and_nothing_is_kept(client, company_id, db_factory, tmp_path):
    response = upload(client, company_id, [("ok.pdf", make_pdf("fine")), ("notes.pdf", b"not really a pdf")])

    assert response.status_code == 415
    assert response.json()["detail"]["code"] == "unsupported_file_type"
    assert response.json()["detail"]["file_name"] == "notes.pdf"
    assert stored(db_factory, tmp_path) == (0, [])


def test_empty_file_is_named_and_nothing_is_kept(client, company_id, db_factory, tmp_path):
    response = upload(client, company_id, [("ok.pdf", make_pdf("fine")), ("empty.pdf", b"")])

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "empty_file"
    assert response.json()["detail"]["file_name"] == "empty.pdf"
    assert stored(db_factory, tmp_path) == (0, [])


def test_broken_pdf_is_named_and_nothing_is_kept(client, company_id, db_factory, tmp_path):
    # Starts like a PDF, so it passes the %PDF- check, but PyMuPDF cannot open it (extractor.py).
    response = upload(client, company_id, [("ok.pdf", make_pdf("fine")), ("broken.pdf", b"%PDF-1.7 broken")])

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "corrupted_file"
    assert response.json()["detail"]["file_name"] == "broken.pdf"
    assert "Could not read the PDF" not in response.text  # PyMuPDF's message is no longer sent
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
    assert response.json()["detail"]["code"] == "document_type_not_allowed"
    assert stored(db_factory, tmp_path) == (0, [])


def test_too_many_files_has_its_code(client, company_id):
    files = [(f"{i}.pdf", make_pdf(str(i))) for i in range(MAX_FILES_PER_UPLOAD + 1)]

    detail = upload(client, company_id, files).json()["detail"]

    assert detail["code"] == "too_many_files"
    assert detail["max_files"] == MAX_FILES_PER_UPLOAD


# --- Document errors (app/errors/documents.py): status, code, and nothing private in the body ---

SECRET = "Confidential revenue figure 987654"


def assert_nothing_private(response, tmp_path):
    """The body never holds document text, a server path, the stored (uuid) file name or a library message."""
    body = response.text
    for leak in (SECRET, str(tmp_path), "uploads", ".pdf.enc", "Traceback", "Failed to open stream", "encrypted"):
        assert leak not in body, leak


def encrypted_pdf(text: str) -> bytes:
    """A PDF that needs a password to open, built in the test (no binary fixture)."""
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), text)
    return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner-pw", user_pw="user-pw")


def test_empty_file_is_refused_with_its_name(client, company_id, db_factory, tmp_path):
    response = upload(client, company_id, [("ok.pdf", make_pdf("fine")), ("blank.pdf", b"")])

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "empty_file"
    assert response.json()["detail"]["file_name"] == "blank.pdf"
    assert stored(db_factory, tmp_path) == (0, [])


def test_password_protected_pdf_is_refused(client, company_id, db_factory, tmp_path):
    response = upload(client, company_id, [("ok.pdf", make_pdf("fine")), ("locked.pdf", encrypted_pdf(SECRET))])

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "password_protected_file"
    assert response.json()["detail"]["file_name"] == "locked.pdf"
    assert_nothing_private(response, tmp_path)
    assert stored(db_factory, tmp_path) == (0, [])


@pytest.mark.parametrize(
    "content",
    [
        b"%PDF-1.7\nthis is not a real pdf body",  # right header, nothing behind it
        make_pdf(SECRET)[:300],  # a real PDF cut short
    ],
    ids=["garbage-after-header", "truncated"],
)
def test_corrupted_pdf_is_refused_without_the_library_message(client, company_id, db_factory, tmp_path, content):
    response = upload(client, company_id, [("ok.pdf", make_pdf("fine")), ("broken.pdf", content)])

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "corrupted_file"
    assert detail["file_name"] == "broken.pdf"
    assert set(detail) == {"code", "message", "file_name"}
    assert_nothing_private(response, tmp_path)
    assert stored(db_factory, tmp_path) == (0, [])


def test_pymupdf_read_error_is_wrapped_and_logged_without_details(
    client, company_id, tmp_path, monkeypatch, caplog
):
    """A PyMuPDF read error whose message holds text and a path: the user and the log get neither."""
    pdf = make_pdf("x")  # built before PyMuPDF is replaced

    def explode(*args, **kwargs):
        raise pymupdf.FileDataError(f"{SECRET} at {tmp_path}/secret.pdf")

    monkeypatch.setattr(pymupdf, "open", explode)

    response = upload(client, company_id, [("a.pdf", pdf)])

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "corrupted_file"
    assert_nothing_private(response, tmp_path)
    assert "FileDataError" in caplog.text
    assert SECRET not in caplog.text and str(tmp_path) not in caplog.text


def test_storage_failure_is_a_generic_500_and_nothing_is_kept(
    client, company_id, db_factory, tmp_path, monkeypatch, caplog
):
    real_save = storage.save_pdf
    calls = []

    def save_then_fail(company_id, data):
        calls.append(1)
        if len(calls) == 2:
            raise OSError(28, "No space left on device", str(tmp_path / "1" / "abc123.pdf.enc"))
        return real_save(company_id, data)

    monkeypatch.setattr(storage, "save_pdf", save_then_fail)

    response = upload(client, company_id, [("a.pdf", make_pdf(SECRET)), ("b.pdf", make_pdf("second"))])

    assert response.status_code == 500
    detail = response.json()["detail"]
    assert detail["code"] == "document_storage_failed"
    assert detail["file_name"] == "b.pdf"
    assert_nothing_private(response, tmp_path)
    assert "OSError" in caplog.text and str(tmp_path) not in caplog.text
    assert stored(db_factory, tmp_path) == (0, [])  # the first file, already written, was removed again


def test_missing_document_is_not_found(client, company_id, tmp_path):
    for response in (
        client.get(f"/companies/{company_id}/documents/999/pages"),
        client.delete(f"/companies/{company_id}/documents/999"),
    ):
        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "document_not_found"
        assert_nothing_private(response, tmp_path)


def test_another_companys_document_looks_exactly_like_a_missing_one(client, company_id, db_factory, tmp_path):
    other_id, other_token = signed_in_company(db_factory, "other@example.com")
    own_token = client.headers["Authorization"]
    client.headers["Authorization"] = f"Bearer {other_token}"
    other_doc = upload(client, other_id, [("theirs.pdf", make_pdf(SECRET))]).json()[0]["id"]
    client.headers["Authorization"] = own_token

    pages = client.get(f"/companies/{company_id}/documents/{other_doc}/pages")
    missing = client.get(f"/companies/{company_id}/documents/999/pages")
    deleted = client.delete(f"/companies/{company_id}/documents/{other_doc}")

    assert pages.status_code == missing.status_code == deleted.status_code == 404
    assert pages.json() == missing.json() == deleted.json()
    assert_nothing_private(pages, tmp_path)
    with db_factory() as db:
        assert db.get(Document, other_doc) is not None  # not deleted


def test_delete_succeeds_when_the_file_cannot_be_removed(client, company_id, db_factory, tmp_path, monkeypatch, caplog):
    document_id = upload(client, company_id, [("a.pdf", make_pdf("x"))]).json()[0]["id"]

    def fail(path):
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(storage, "delete_file", fail)

    response = client.delete(f"/companies/{company_id}/documents/{document_id}")

    assert response.status_code == 204
    with db_factory() as db:
        assert db.get(Document, document_id) is None
    assert f"Document {document_id}" in caplog.text and "PermissionError" in caplog.text
    assert str(tmp_path) not in caplog.text and ".pdf.enc" not in caplog.text


def test_scanned_pdf_is_still_accepted_with_a_warning(client, company_id):
    response = upload(client, company_id, [("scan.pdf", make_pdf(""))])

    assert response.status_code == 201
    assert response.json()[0]["warning"]


def test_failed_cleanup_keeps_the_original_error(client, company_id, db_factory, tmp_path, monkeypatch, caplog):
    """The third file is not a PDF; removing the two already stored files fails: the user still gets
    unsupported_file_type for that file, and the log has positions and the error type, never a path."""
    def fail(path):
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(storage, "delete_file", fail)

    response = upload(client, company_id, [("a.pdf", make_pdf("one")), ("b.pdf", make_pdf("two")),
                                           ("notes.pdf", b"not really a pdf")])

    assert response.status_code == 415
    assert response.json()["detail"]["code"] == "unsupported_file_type"
    assert response.json()["detail"]["file_name"] == "notes.pdf"
    assert_nothing_private(response, tmp_path)
    assert "stored file 1 of 2" in caplog.text and "stored file 2 of 2" in caplog.text
    assert "PermissionError" in caplog.text
    assert str(tmp_path) not in caplog.text and ".pdf.enc" not in caplog.text
    with db_factory() as db:
        assert db.query(Document).count() == 0  # rows rolled back


# --- An exception from outside PyMuPDF during upload (a bug): nothing kept, a safe 500, logged on the server ---


def explode_on_second_extraction(monkeypatch, tmp_path):
    """The first file is read and stored; reading the second raises a RuntimeError whose text holds content and a path."""
    real_open = pymupdf.open
    calls = []

    def open_or_explode(*args, **kwargs):
        if kwargs.get("stream") is not None:
            calls.append(1)
            if len(calls) == 2:
                raise RuntimeError(f"{SECRET} at {tmp_path}/secret.pdf")
        return real_open(*args, **kwargs)

    monkeypatch.setattr(pymupdf, "open", open_or_explode)


def test_unexpected_upload_error_keeps_nothing(client, company_id, db_factory, tmp_path, monkeypatch):
    first, second = make_pdf(SECRET), make_pdf("second")  # built before PyMuPDF is replaced
    explode_on_second_extraction(monkeypatch, tmp_path)

    with pytest.raises(RuntimeError):  # the test client re-raises server errors by default
        upload(client, company_id, [("a.pdf", first), ("b.pdf", second)])

    assert stored(db_factory, tmp_path) == (0, [])  # the first file, already written, was removed; no row


def test_unexpected_upload_error_is_a_safe_json_500_and_logged(client, company_id, db_factory, tmp_path, monkeypatch, caplog):
    from fastapi.testclient import TestClient

    from app.main import app

    first, second = make_pdf(SECRET), make_pdf("second")
    explode_on_second_extraction(monkeypatch, tmp_path)
    safe_client = TestClient(app, raise_server_exceptions=False)  # answers as a real server does
    safe_client.headers.update(client.headers)

    response = upload(safe_client, company_id, [("a.pdf", first), ("b.pdf", second)])

    assert response.status_code == 500
    assert response.headers["content-type"].startswith("application/json")
    assert response.json() == {"detail": {"code": "internal_error", "message": response.json()["detail"]["message"]}}
    assert_nothing_private(response, tmp_path)
    assert "RuntimeError" not in response.text and "secret.pdf" not in response.text
    assert "RuntimeError" in caplog.text  # logged on the server
    assert stored(db_factory, tmp_path) == (0, [])
