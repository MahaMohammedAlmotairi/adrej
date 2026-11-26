"""Tests for encryption at rest (app/services/crypto.py; run from backend/: python -m pytest)."""

import asyncio

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import text

from app.main import app, lifespan
from app.migrations import ENCRYPTED_COLUMNS, encrypt_existing_files, encrypt_existing_rows
from app.models import Assessment, AssessmentElement, AssessmentResult, Company, Document, DocumentPage, Requirement
from app.services import crypto, storage
from tests.test_document_upload import company_id, make_pdf, signed_in_company, upload  # noqa: F401  (fixture)

SECRET = "Rimaal board resolution 2024: confidential figure 7,450,000 SAR"
SECRET_AR = "قرار مجلس الإدارة السري"


@pytest.fixture
def other_key(monkeypatch):
    """Switch to another valid key for the rest of the test (data written before cannot be decrypted)."""
    def switch():
        monkeypatch.setenv(crypto.KEY_ENV_VAR, Fernet.generate_key().decode())
        crypto.reset_key_cache()
    yield switch
    crypto.reset_key_cache()  # monkeypatch restores the test run's key; read it again


def engine_of(db_factory):
    return db_factory.kw["bind"]


# --- The crypto module ---------------------------------------------------------------------------------------

def test_encrypt_then_decrypt_returns_the_same_data():
    data = make_pdf(SECRET)
    token = crypto.encrypt_bytes(data)
    assert token != data and SECRET.encode() not in token
    assert crypto.decrypt_bytes(token) == data
    for value in (SECRET, SECRET_AR, ""):
        assert crypto.decrypt_text(crypto.encrypt_text(value)) == value


def test_tampered_data_raises_decryption_error():
    token = bytearray(crypto.encrypt_bytes(b"some document bytes"))
    token[40] = ord("A") if token[40] != ord("A") else ord("B")
    with pytest.raises(crypto.DecryptionError):
        crypto.decrypt_bytes(bytes(token))
    with pytest.raises(crypto.DecryptionError):
        crypto.decrypt_text("gAAAAAnot-a-real-token")


def test_wrong_key_raises_decryption_error(other_key):
    token = crypto.encrypt_text(SECRET)
    other_key()
    with pytest.raises(crypto.DecryptionError):
        crypto.decrypt_text(token)


@pytest.mark.parametrize("value", ["", "not-a-valid-fernet-key-but-a-secret-string"])
def test_missing_or_invalid_key_stops_with_a_message_without_the_key(monkeypatch, value):
    monkeypatch.setenv(crypto.KEY_ENV_VAR, value)  # an empty variable is not overridden by backend/.env
    crypto.reset_key_cache()
    try:
        with pytest.raises(crypto.EncryptionKeyError) as error:
            crypto.check_key()
        assert crypto.KEY_ENV_VAR in str(error.value)
        assert not value or value not in str(error.value)

        # The server refuses to start (the lifespan stops before adrej.db or uploads/ is opened).
        with pytest.raises(SystemExit) as stopped:
            asyncio.run(lifespan(app).__aenter__())
        assert crypto.KEY_ENV_VAR in str(stopped.value)
        assert not value or value not in str(stopped.value)
    finally:
        monkeypatch.undo()
        crypto.reset_key_cache()


# --- What is stored on disk and in the database --------------------------------------------------------------

def test_the_stored_file_does_not_contain_the_original(client, company_id, tmp_path):  # noqa: F811
    original = make_pdf(SECRET)
    assert upload(client, company_id, [("board.pdf", original)]).status_code == 201

    [path] = [p for p in tmp_path.rglob("*") if p.is_file()]
    stored = path.read_bytes()
    assert path.name.endswith(".pdf.enc")
    assert stored.startswith(crypto.TOKEN_PREFIX.encode())
    assert b"%PDF-" not in stored and SECRET.encode() not in stored and original not in stored
    assert storage.load_pdf(path) == original  # decrypted in memory, byte for byte


def test_document_text_is_stored_encrypted(client, company_id, db_factory):  # noqa: F811
    assert upload(client, company_id, [("board.pdf", make_pdf(SECRET))]).status_code == 201

    with engine_of(db_factory).connect() as conn:
        raw = [conn.execute(text("SELECT extracted_text FROM documents")).scalar_one()]
        raw += conn.execute(text("SELECT text FROM document_pages")).scalars().all()
    for value in raw:
        assert value.startswith(crypto.TOKEN_PREFIX) and "Rimaal" not in value

    # Through the app the text is the original, and the list measures the plaintext, not the ciphertext.
    with db_factory() as db:
        document = db.query(Document).one()
        assert document.extracted_text == SECRET and document.pages[0].text == SECRET
    [listed] = client.get(f"/companies/{company_id}/documents").json()
    assert listed["text_length"] == len(SECRET)


def test_results_and_elements_are_stored_encrypted(db_factory):
    with db_factory() as db:
        company = Company(name="Co")
        db.add_all([company, Requirement(checklist_id="CHK-001", evaluated_by="MODEL")])
        db.flush()
        assessment = Assessment(company_id=company.id, status="completed")
        assessment.results = [AssessmentResult(
            checklist_id="CHK-001", status="Not Met", evidence=f'board.pdf, page 2: "{SECRET}"', gap=SECRET,
            recommendation=SECRET, gap_ar=SECRET_AR, recommendation_ar=SECRET_AR,
            elements=[AssessmentElement(element_id="16(2)", text="regulation text", verdict="missing",
                                        model_verdict="missing", quote=SECRET, note=SECRET, note_ar=SECRET_AR)],
        )]
        db.add(assessment)
        db.commit()

    with engine_of(db_factory).connect() as conn:
        for table, column in ENCRYPTED_COLUMNS:
            if table.startswith("assessment"):
                value = conn.execute(text(f"SELECT {column} FROM {table}")).scalar_one()
                assert value.startswith(crypto.TOKEN_PREFIX), (table, column)
                assert "Rimaal" not in value and "مجلس" not in value
        # Not document content, so not encrypted.
        assert conn.execute(text("SELECT text FROM assessment_elements")).scalar_one() == "regulation text"

    with db_factory() as db:
        result = db.query(AssessmentResult).one()
        assert (result.gap, result.gap_ar, result.elements[0].quote) == (SECRET, SECRET_AR, SECRET)


def test_modified_or_wrong_key_data_gives_a_clear_error_and_the_server_keeps_running(
    client, company_id, db_factory  # noqa: F811
):
    assert upload(client, company_id, [("board.pdf", make_pdf(SECRET))]).status_code == 201
    document_id = client.get(f"/companies/{company_id}/documents").json()[0]["id"]
    with engine_of(db_factory).begin() as conn:
        token = conn.execute(text("SELECT text FROM document_pages")).scalar_one()
        conn.execute(text("UPDATE document_pages SET text = :t"), {"t": token[:-6] + "AAAAAA"})
        conn.execute(text("UPDATE documents SET extracted_text = :t"), {"t": token[:-6] + "AAAAAA"})

    response = client.get(f"/companies/{company_id}/documents/{document_id}/pages")
    assert response.status_code == 500
    assert response.json()["detail"]["code"] == "decryption_failed"
    assert SECRET not in response.text
    assert client.get("/health").status_code == 200  # still running
    # Deleting a document never needs to decrypt its text, so it still works.
    assert client.delete(f"/companies/{company_id}/documents/{document_id}").status_code == 204


def test_assessment_read_with_a_wrong_key_gives_decryption_failed(client, db_factory, other_key):
    company_id, token = signed_in_company(db_factory, "owner@example.com")
    _, other_token = signed_in_company(db_factory, "other@example.com")
    with db_factory() as db:
        db.add(Requirement(checklist_id="CHK-001", evaluated_by="MODEL", score_group="DOCS_GOVERNANCE"))
        assessment = Assessment(company_id=company_id, status="completed", overall_score=50.0, readiness_level="Medium")
        assessment.results = [AssessmentResult(
            checklist_id="CHK-001", status="Partially Met", gap=SECRET, gap_ar=SECRET_AR,
            elements=[AssessmentElement(element_id="16(2)", text="regulation text", verdict="partly",
                                        model_verdict="partly", quote=SECRET, note=SECRET)],
        )]
        db.add(assessment)
        db.commit()
        assessment_id = assessment.id
    owner = {"Authorization": f"Bearer {token}"}

    ok = client.get(f"/assessments/{assessment_id}", headers=owner)
    assert ok.status_code == 200
    assert ok.json()["results"][0]["gap"] == SECRET and ok.json()["results"][0]["elements"][0]["quote"] == SECRET

    other_key()
    response = client.get(f"/assessments/{assessment_id}", headers=owner)
    assert response.status_code == 500
    assert response.json() == {"detail": {"code": "decryption_failed", "message": str(crypto.DecryptionError())}}
    assert SECRET not in response.text
    # Another company's user still gets 404: the results are only loaded after the ownership check.
    assert client.get(f"/assessments/{assessment_id}",
                      headers={"Authorization": f"Bearer {other_token}"}).status_code == 404
    # The history list holds no encrypted field, so it still works; the server keeps running.
    assert client.get("/assessments", headers=owner).status_code == 200
    assert client.get("/health").status_code == 200


def test_delete_removes_the_encrypted_file(client, company_id, tmp_path):  # noqa: F811
    assert upload(client, company_id, [("board.pdf", make_pdf(SECRET))]).status_code == 201
    document_id = client.get(f"/companies/{company_id}/documents").json()[0]["id"]
    assert client.delete(f"/companies/{company_id}/documents/{document_id}").status_code == 204
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


# --- Migration of data saved before encryption at rest -------------------------------------------------------

def test_migration_encrypts_plaintext_rows_and_a_second_run_changes_nothing(db_factory, other_key):
    engine = engine_of(db_factory)
    with engine.begin() as conn:  # rows as an older adrej.db holds them: plaintext, written without the ORM
        conn.execute(text("INSERT INTO companies (id, name, created_at) VALUES (1, 'Old Co', '2026-01-01')"))
        conn.execute(text("INSERT INTO documents (id, company_id, document_type, original_name, file_path, "
                          "extracted_text, uploaded_at) VALUES (1, 1, 'board_information', 'board.pdf', "
                          "'uploads/1/x.pdf', :t, '2026-01-01')"), {"t": SECRET})
        conn.execute(text("INSERT INTO document_pages (id, document_id, page_number, text) VALUES (1, 1, 1, :t)"),
                     {"t": SECRET_AR})
        conn.execute(text("INSERT INTO document_pages (id, document_id, page_number, text) VALUES (2, 1, 2, :t)"),
                     {"t": "page two"})

    encrypt_existing_rows(engine)

    def raw():
        with engine.connect() as conn:
            return (conn.execute(text("SELECT extracted_text FROM documents")).scalars().all()
                    + conn.execute(text("SELECT text FROM document_pages ORDER BY id")).scalars().all())

    first = raw()
    assert all(v.startswith(crypto.TOKEN_PREFIX) for v in first)
    assert [crypto.decrypt_text(v) for v in first] == [SECRET, SECRET_AR, "page two"]
    with db_factory() as db:
        assert db.get(DocumentPage, 1).text == SECRET_AR

    encrypt_existing_rows(engine)  # second run: nothing changes
    assert raw() == first

    other_key()  # with another key the values are left as they are, never encrypted twice
    encrypt_existing_rows(engine)
    assert raw() == first


def test_migration_encrypts_plaintext_files_and_a_second_run_changes_nothing(tmp_path):
    original = make_pdf(SECRET)
    old = tmp_path / "1" / "old.pdf"
    old.parent.mkdir()
    old.write_bytes(original)
    already = tmp_path / "1" / "new.pdf.enc"
    already.write_bytes(crypto.encrypt_bytes(original))
    already_bytes = already.read_bytes()

    encrypt_existing_files(tmp_path)

    encrypted = old.read_bytes()
    assert encrypted.startswith(crypto.TOKEN_PREFIX.encode()) and b"%PDF-" not in encrypted
    assert storage.load_pdf(old) == original  # same name, so documents.file_path stays valid
    assert already.read_bytes() == already_bytes
    assert sorted(p.name for p in tmp_path.rglob("*")) == ["1", "new.pdf.enc", "old.pdf"]  # no .tmp left

    encrypt_existing_files(tmp_path)  # second run: nothing changes
    assert old.read_bytes() == encrypted and already.read_bytes() == already_bytes
