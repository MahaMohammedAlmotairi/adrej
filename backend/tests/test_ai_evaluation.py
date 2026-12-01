"""Tests for running the AI evaluator inside an assessment, with a fake evaluator (no API calls)."""

import pytest

from app.ai.arabic import ARABIC_VERSION
from app.ai.evaluator import ElementResult, ItemResult
from app.models import Company, Document, DocumentPage, Requirement
from app.services import ai_evaluation
from app.services.assessment import PENDING_AI, run_assessment

COMPLETE = {
    "legal_form": "LLC",
    "market": "Main",
    "has_employee_share_plan": False,
    "has_material_restructuring": False,
    "has_government_approvals": False,
}
REGULATION = "Corporate Governance Regulations, Article 16(2): the majority shall be Non-Executive Directors."


def fake_result(status="Partially Met"):
    element = ElementResult("16(2)", "the majority shall be Non-Executive Directors.", "covered", "covered",
                            3, "four of the seven directors are non-executive", True, "Board list on page 3.")
    return ItemResult(status=status, model_status=status, evidence_page=3,
                      evidence_quote=element.quote, quote_verified=True, downgraded=False, reasoning="",
                      gap="Article 16(3) (not in the document): ...", recommendation="Amend ... Article 16(3).",
                      model="fake", elements=[element])


@pytest.fixture
def calls(monkeypatch):
    """Use a fake client and evaluator; returns the list of evaluator calls."""
    calls = []

    def fake_evaluate(client, **kwargs):
        calls.append(kwargs)
        return fake_result()

    monkeypatch.setattr(ai_evaluation, "openai_client", lambda: object())
    monkeypatch.setattr(ai_evaluation, "evaluate_requirement", fake_evaluate)
    return calls


def company_with(db, *documents):
    """A complete company with documents given as (type, file name, [page texts])."""
    db.add(Requirement(checklist_id="CG-01", evaluated_by="MODEL", score_group="DOCS_GOVERNANCE",
                       condition_text="Board composition", evidence_document="board_information",
                       regulation_text=REGULATION))
    company = Company(name="شركة النخبة", **COMPLETE)
    db.add(company)
    db.flush()
    for doc_type, name, texts in documents:
        document = Document(company_id=company.id, document_type=doc_type, original_name=name, file_path=name)
        document.pages = [DocumentPage(page_number=n, text=t) for n, t in enumerate(texts, start=1)]
        db.add(document)
    db.commit()
    db.refresh(company)
    return company


BOARD = ("board_information", "board.pdf", ["Board list", "", "Four of the seven directors are non-executive."])


def test_model_item_is_judged_on_the_pages_of_its_document_type(db_factory, calls):
    with db_factory() as db:
        company = company_with(db, BOARD, ("financial_statements", "fs.pdf", ["Balance sheet"]))
        result = run_assessment(db, company).results[0]

        assert [c["checklist_id"] for c in calls] == ["CG-01"]
        assert calls[0]["title"] == "Board composition"
        assert calls[0]["document_type"] == "board_information"
        assert calls[0]["pages"] == [(1, "Board list"), (3, "Four of the seven directors are non-executive.")]
        assert [e.id for e in calls[0]["elements"]] == ["16(2)"]
        assert calls[0]["guidance"].startswith("Count independent directors")

        assert result.status == "Partially Met"
        assert result.evidence == 'board.pdf, page 3: "four of the seven directors are non-executive"'
        assert result.gap.startswith("Article 16(3)")
        assert result.prompt_version == fake_result().prompt_version
        element = result.elements[0]
        assert (element.element_id, element.verdict, element.document, element.page) == ("16(2)", "covered", "board.pdf", 3)


def test_model_item_without_its_document_is_not_sent(db_factory, calls):
    with db_factory() as db:
        result = run_assessment(db, company_with(db)).results[0]

    assert calls == []
    assert result.status == "Insufficient Evidence"
    assert result.gap == 'No "board information" document with readable text was uploaded.'


def test_model_items_stay_pending_without_an_api_key(db_factory):
    with db_factory() as db:
        result = run_assessment(db, company_with(db, BOARD)).results[0]

    assert result.status == PENDING_AI


def test_failed_call_leaves_the_item_pending(db_factory, calls, monkeypatch):
    def broken(client, **kwargs):
        raise TimeoutError

    monkeypatch.setattr(ai_evaluation, "evaluate_requirement", broken)
    with db_factory() as db:
        result = run_assessment(db, company_with(db, BOARD)).results[0]

    assert result.status == PENDING_AI
    assert result.evidence == "AI evaluation failed (TimeoutError)."


def test_item_without_regulation_text_is_not_sent(db_factory, calls):
    with db_factory() as db:
        company = company_with(db, BOARD)
        db.get(Requirement, "CG-01").regulation_text = None
        result = run_assessment(db, company).results[0]

    assert calls == []
    assert result.status == PENDING_AI


def test_elements_are_returned_by_the_api(client, db_factory, calls):
    from app import policy
    from app.auth_models import PolicyAcceptance, User
    from app.services.auth import create_session, hash_password

    with db_factory() as db:
        company = company_with(db, BOARD)
        user = User(email="r@example.com", password_hash=hash_password("x" * 8), company_id=company.id, is_active=True)
        db.add(user)
        # Shared helper: the user has accepted the current policy (tests/test_policy_consent.py covers the rest).
        db.add(PolicyAcceptance(user=user, policy_version=policy.CURRENT_POLICY_VERSION))
        db.flush()
        token, _ = create_session(db, user)
        db.commit()

    headers = {"Authorization": f"Bearer {token}"}
    created = client.post("/assessments", headers=headers).json()
    body = client.get(f"/assessments/{created['id']}", headers=headers).json()

    elements = body["results"][0]["elements"]
    assert elements[0]["element_id"] == "16(2)" and elements[0]["page"] == 3
    assert elements[0]["note_ar"] is None  # covered: nothing to translate
    result = body["results"][0]
    assert (result["status_ar"], result["arabic_version"]) == ("مستوفى جزئياً", ARABIC_VERSION)
    assert result["title_ar"] and result["gap_ar"] is not None
    assert body["groups"][1] == {"group": "DOCS_GOVERNANCE", "weight": 25, "earned": 0.5, "scoreable": 1, "score": 50.0}


def partly_result():
    """A Partially Met result with one gap element (partly), as the evaluator returns it."""
    result = fake_result()
    result.elements.append(ElementResult("16(3)", "the majority shall be independent.", "partly", "partly",
                                         3, "two of the seven directors are independent", True,
                                         "Only two directors are independent."))
    return result


def test_model_item_gets_its_arabic_texts(db_factory, calls, monkeypatch):
    from app.ai import arabic

    translated = []

    def fake_translate(client, notes, model=None):
        translated.append(notes)
        return {"16(3)": "عضوان فقط من أعضاء مجلس الإدارة مستقلان."}

    monkeypatch.setattr(ai_evaluation, "evaluate_requirement", lambda client, **kwargs: partly_result())
    monkeypatch.setattr(arabic, "translate_notes", fake_translate)
    with db_factory() as db:
        result = run_assessment(db, company_with(db, BOARD)).results[0]

    assert translated == [{"16(3)": "Only two directors are independent."}]  # only the gap's note is sent
    assert result.gap.startswith("Article 16(3)")  # the English is kept as it was
    assert "عضوان فقط من أعضاء مجلس الإدارة مستقلان." in result.gap_ar
    assert result.recommendation_ar.startswith("يُرجى تعديل المستندات")
    assert result.arabic_version == arabic.ARABIC_VERSION
    assert result.status_ar == "مستوفى جزئياً"
    assert result.title_ar == arabic.item_title_ar("CG-01")
    assert [e.note_ar for e in result.elements] == [None, "عضوان فقط من أعضاء مجلس الإدارة مستقلان."]


def test_failed_translation_keeps_the_english_inside_the_arabic_fields(db_factory, calls, monkeypatch):
    import httpx2
    from openai import APITimeoutError

    from app.ai import arabic

    def broken(client, notes, model=None):  # what the OpenAI client raises on a timeout
        raise APITimeoutError(request=httpx2.Request("POST", "https://example.com"))

    monkeypatch.setattr(ai_evaluation, "evaluate_requirement", lambda client, **kwargs: partly_result())
    monkeypatch.setattr(arabic, "translate_notes", broken)
    with db_factory() as db:
        result = run_assessment(db, company_with(db, BOARD)).results[0]

    assert result.status == "Partially Met"  # the evaluation is not affected
    assert "Only two directors are independent." in result.gap_ar
    assert [e.note_ar for e in result.elements] == [None, None]


def test_model_item_without_its_document_has_an_arabic_gap(db_factory, calls):
    with db_factory() as db:
        result = run_assessment(db, company_with(db)).results[0]

    assert result.gap_ar == "لم يُرفع مستند «معلومات المجلس والتنفيذيين» بنص قابل للقراءة."
    assert result.status_ar == "لا توجد أدلة كافية"



def test_authentication_error_leaves_the_item_pending(
    db_factory, calls, monkeypatch
):
    import httpx2
    from openai import AuthenticationError

    response = httpx2.Response(
        401,
        request=httpx2.Request("GET", "https://example.com"),
    )

    error = AuthenticationError(
        "Invalid API key",
        response=response,
        body={"message": "Invalid API key"},
    )

    def broken(client, **kwargs):
        raise error

    monkeypatch.setattr(
        ai_evaluation,
        "evaluate_requirement",
        broken,
    )

    with db_factory() as db:
        result = run_assessment(
            db,
            company_with(db, BOARD),
        ).results[0]

    assert result.status == PENDING_AI
    assert result.evidence == (
        "OpenAI authentication failed (AuthenticationError)."
    )



def test_rate_limit_error_leaves_the_item_pending(
    db_factory, calls, monkeypatch
):
    import httpx2
    from openai import RateLimitError

    response = httpx2.Response(
        429,
        request=httpx2.Request("GET", "https://example.com"),
    )

    error = RateLimitError(
        "Rate limit exceeded",
        response=response,
        body={"message": "Rate limit exceeded"},
    )

    def broken(client, **kwargs):
        raise error

    monkeypatch.setattr(
        ai_evaluation,
        "evaluate_requirement",
        broken,
    )

    with db_factory() as db:
        result = run_assessment(
            db,
            company_with(db, BOARD),
        ).results[0]

    assert result.status == PENDING_AI
    assert result.evidence == (
        "OpenAI rate limit failed (RateLimitError)."
    )


def test_api_timeout_error_leaves_the_item_pending(
    db_factory, calls, monkeypatch
):
    import httpx2
    from openai import APITimeoutError

    request = httpx2.Request(
        "POST",
        "https://example.com",
    )
    error = APITimeoutError(request=request)

    def broken(client, **kwargs):
        raise error

    monkeypatch.setattr(
        ai_evaluation,
        "evaluate_requirement",
        broken,
    )

    with db_factory() as db:
        result = run_assessment(
            db,
            company_with(db, BOARD),
        ).results[0]

    assert result.status == PENDING_AI
    assert result.evidence == (
        "OpenAI request timeout failed (APITimeoutError)."
    )



def test_api_connection_error_leaves_the_item_pending(
    db_factory, calls, monkeypatch
):
    import httpx2
    from openai import APIConnectionError

    request = httpx2.Request(
        "POST",
        "https://example.com",
    )
    error = APIConnectionError(
        message="Connection failed",
        request=request,
    )

    def broken(client, **kwargs):
        raise error

    monkeypatch.setattr(
        ai_evaluation,
        "evaluate_requirement",
        broken,
    )

    with db_factory() as db:
        result = run_assessment(
            db,
            company_with(db, BOARD),
        ).results[0]

    assert result.status == PENDING_AI
    assert result.evidence == (
        "OpenAI connection failed (APIConnectionError)."
    )



def test_bad_request_error_leaves_the_item_pending(
    db_factory, calls, monkeypatch
):
    import httpx2
    from openai import BadRequestError

    response = httpx2.Response(
        400,
        request=httpx2.Request("POST", "https://example.com"),
    )

    error = BadRequestError(
        "Invalid request",
        response=response,
        body={"message": "Invalid request"},
    )

    def broken(client, **kwargs):
        raise error

    monkeypatch.setattr(
        ai_evaluation,
        "evaluate_requirement",
        broken,
    )

    with db_factory() as db:
        result = run_assessment(
            db,
            company_with(db, BOARD),
        ).results[0]

    assert result.status == PENDING_AI
    assert result.evidence == (
        "OpenAI invalid request failed (BadRequestError)."
    )



def test_api_status_error_leaves_the_item_pending(
    db_factory, calls, monkeypatch
):
    import httpx2
    from openai import APIStatusError

    response = httpx2.Response(
        503,
        request=httpx2.Request("POST", "https://example.com"),
    )

    error = APIStatusError(
        "Service unavailable",
        response=response,
        body={"message": "Service unavailable"},
    )

    def broken(client, **kwargs):
        raise error

    monkeypatch.setattr(
        ai_evaluation,
        "evaluate_requirement",
        broken,
    )

    with db_factory() as db:
        result = run_assessment(
            db,
            company_with(db, BOARD),
        ).results[0]

    assert result.status == PENDING_AI
    assert result.evidence == (
        "OpenAI API status failed (APIStatusError)."
    )



def test_openai_error_leaves_the_item_pending(
    db_factory, calls, monkeypatch
):
    from openai import OpenAIError

    error = OpenAIError("Generic OpenAI failure")

    def broken(client, **kwargs):
        raise error

    monkeypatch.setattr(
        ai_evaluation,
        "evaluate_requirement",
        broken,
    )

    with db_factory() as db:
        result = run_assessment(
            db,
            company_with(db, BOARD),
        ).results[0]

    assert result.status == PENDING_AI
    assert result.evidence == (
        "OpenAI API failed (OpenAIError)."
    )



def test_openai_client_initialization_error_leaves_items_pending(
    db_factory, monkeypatch
):
    from openai import OpenAIError

    def broken_client():
        raise OpenAIError("Client initialization failed")

    monkeypatch.setattr(
        ai_evaluation,
        "openai_client",
        broken_client,
    )

    with db_factory() as db:
        company = company_with(db, BOARD)
        result = run_assessment(db, company).results[0]

    assert result.status == PENDING_AI
    assert result.evidence == (
        "OpenAI client initialization failed (OpenAIError)."
    )


def test_one_failed_requirement_does_not_stop_others(
    db_factory, calls, monkeypatch
):
    monkeypatch.setattr(
        ai_evaluation,
        "arabic_result",
        lambda client, checklist_id, result: {},
    )

    monkeypatch.setattr(
        ai_evaluation,
        "guidance_for",
        lambda checklist_id: "",
    )

    def evaluate_with_one_failure(client, **kwargs):
        if kwargs["checklist_id"] == "CG-01":
            raise TimeoutError("Simulated failure")

        return fake_result()

    monkeypatch.setattr(
        ai_evaluation,
        "evaluate_requirement",
        evaluate_with_one_failure,
    )

    with db_factory() as db:
        company = company_with(db, BOARD)

        second_requirement = Requirement(
            checklist_id="CG-02",
            evaluated_by="MODEL",
            score_group="DOCS_GOVERNANCE",
            condition_text="Additional board requirement",
            evidence_document="board_information",
            regulation_text=REGULATION,
        )
        db.add(second_requirement)
        db.commit()

        requirements = [
            db.get(Requirement, "CG-01"),
            db.get(Requirement, "CG-02"),
        ]

        documents = (
            db.query(Document)
            .filter(Document.company_id == company.id)
            .all()
        )

        results = ai_evaluation.evaluate_model_requirements(
            requirements,
            documents,
        )

    assert results["CG-01"].status == PENDING_AI
    assert results["CG-02"].status == "Partially Met"
