import pymupdf
import pytest

from app.models import Company, Document, Requirement
from app.services import storage
from app.services.documents import MAX_FILES_PER_UPLOAD

DOC_TYPE = "financial_statements"


def make_pdf(text: str) -> bytes:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), text)
    return doc.tobytes()


@pytest.fixture
def company_id(db_factory, tmp_path, monkeypatch):
    """A company and an allowed document type; files are written to a temp folder."""
    monkeypatch.setattr(storage, "UPLOAD_DIR", tmp_path)
    with db_factory() as db:
        db.add(Requirement(checklist_id="CHK-001", evaluated_by="DOC", evidence_document=DOC_TYPE))
        company = Company(name="Test Co")
        db.add(company)
        db.commit()
        return company.id


def upload(client, company_id, files):
    return client.post(
        f"/companies/{company_id}/documents",
        data={"document_type": DOC_TYPE},
        files=[("file", (name, content, "application/pdf")) for name, content in files],
    )


def stored(db_factory, tmp_path):
    with db_factory() as db:
        rows = db.query(Document).count()
    return rows, list(tmp_path.rglob("*.pdf"))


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


def test_too_many_files_is_rejected(client, company_id, db_factory, tmp_path):
    files = [(f"{i}.pdf", make_pdf(str(i))) for i in range(MAX_FILES_PER_UPLOAD + 1)]

    response = upload(client, company_id, files)

    assert response.status_code == 400
    assert stored(db_factory, tmp_path) == (0, [])
