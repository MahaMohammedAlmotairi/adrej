"""Offline tests for the element-level evaluator: no API key, no network.

Run from backend/:  python -m pytest -q tests
"""
import json
from types import SimpleNamespace

from app.ai.elements import split_elements
from app.ai.evaluator import derive_status, evaluate_requirement

PAGES = [(10, "The Board consists of seven (7) members. Omar Abdulaziz Al-Harbi is independent."),
         (11, "Breaches of this code are reported to the Chief Executive Officer and may lead to discipline.")]


class FakeClient:
    """Returns the queued JSON answers in order, like client.responses.create would."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []
        self.responses = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        usage = SimpleNamespace(input_tokens=100, output_tokens=10, input_tokens_details=SimpleNamespace(cached_tokens=0))
        return SimpleNamespace(output_text=json.dumps(self.answers.pop(0)), usage=usage)


def el(id_, verdict, quote="", page=None, note="n"):
    return {"id": id_, "verdict": verdict, "page": page, "quote": quote, "note": note}


def test_derive_status():
    assert derive_status(["covered", "covered"]) == "Met"
    assert derive_status(["covered", "violated"]) == "Not Met"
    assert derive_status(["covered", "missing"]) == "Partially Met"
    assert derive_status(["partly"]) == "Partially Met"
    assert derive_status(["missing", "missing"]) == "Not Met"
    assert derive_status(["missing", "not_shown"]) == "Not Met"
    assert derive_status(["not_shown"]) == "Insufficient Evidence"
    assert derive_status([]) == "Met"


TWO = ("Corporate Governance Regulations, Article 16: The following shall be taken into consideration:\n"
       "Corporate Governance Regulations, Article 16(2): the majority shall be Non-Executive Directors.\n"
       "Corporate Governance Regulations, Article 16(3): at least two Independent Directors.")


def test_split_marks_lead_in_as_context():
    els = split_elements("CG-01", TWO)
    assert [(e.id, e.role) for e in els] == [("16", "context"), ("16(2)", "element"), ("16(3)", "element")]


def test_invented_quote_is_not_trusted():
    client = FakeClient({"elements": [el("16(2)", "covered", "Four of the seven directors are non-executive", 10),
                                      el("16(3)", "violated", "Omar Abdulaziz Al-Harbi is independent.", 10)]},
                        {"elements": [{"id": "16(2)", "found": False, "page": None, "quote": "", "note": "no"}]})
    r = evaluate_requirement(client, "CG-01", "t", split_elements("CG-01", TWO), "board_information", PAGES)
    first = {e.id: e for e in r.elements}
    assert first["16(2)"].verdict == "not_shown" and first["16(2)"].changed_by == "quote check"
    assert first["16(3)"].verdict == "violated" and first["16(3)"].quote_verified
    assert r.status == "Not Met"
    assert "Article 16(3)" in r.gap and "Regulation:" in r.gap


def test_recheck_removes_a_false_gap():
    client = FakeClient({"elements": [el("16(2)", "missing"), el("16(3)", "covered", "Omar Abdulaziz Al-Harbi is independent.", 10)]},
                        {"elements": [{"id": "16(2)", "found": True, "page": 10,
                                       "quote": "The Board consists of seven (7) members.", "note": "found"}]})
    r = evaluate_requirement(client, "CG-01", "t", split_elements("CG-01", TWO), "board_information", PAGES)
    assert {e.id: e.verdict for e in r.elements} == {"16(2)": "covered", "16(3)": "covered"}
    assert r.status == "Met" and r.gap == "" and len(client.calls) == 2


def test_recheck_with_invented_quote_changes_nothing():
    client = FakeClient({"elements": [el("16(2)", "missing"), el("16(3)", "covered", "Omar Abdulaziz Al-Harbi is independent.", 10)]},
                        {"elements": [{"id": "16(2)", "found": True, "page": 10, "quote": "not in the page at all, really", "note": "x"}]})
    r = evaluate_requirement(client, "CG-01", "t", split_elements("CG-01", TWO), "board_information", PAGES)
    assert {e.id: e.verdict for e in r.elements}["16(2)"] == "missing" and r.status == "Partially Met"


def test_not_applicable_needs_scope_words_for_policies():
    reg = ("Rules on the Offer of Securities and Continuing Obligations, Article 65(a)(14): any change in its external auditors;\n"
           "Rules on the Offer of Securities and Continuing Obligations, Article 65(a)(33): any decision not to make payment in "
           "respect of debt instruments or convertible debt instruments; or")
    client = FakeClient({"elements": [el("65(a)(14)", "not_applicable"), el("65(a)(33)", "not_applicable")]},
                        {"elements": [{"id": "65(a)(14)", "found": False, "page": None, "quote": "", "note": "no"}]})
    r = evaluate_requirement(client, "POL-01", "t", split_elements("POL-01", reg), "disclosure_and_insider_policies", PAGES)
    v = {e.id: (e.verdict, e.changed_by) for e in r.elements}
    assert v["65(a)(14)"] == ("not_shown", "scope check")      # an event a policy must cover: never N/A
    assert v["65(a)(33)"] == ("not_applicable", "")            # debt instruments: outside scope
    assert r.status == "Insufficient Evidence"


def test_any_must_element_is_conditional_but_policy_events_are_not():
    """v11.3: "Any restriction ... must be approved" applies only if a restriction exists (LR-04 6(b))."""
    lr = ("Listing Rules, Article 6(b): Any restriction on transferability of securities must be approved by the "
          "Authority at the time of listing.")
    client = FakeClient({"elements": [el("6(b)", "not_applicable")]})
    r = evaluate_requirement(client, "LR-04", "t", split_elements("LR-04", lr), "articles_of_association", PAGES)
    assert [(e.verdict, e.changed_by) for e in r.elements] == [("not_applicable", "")]

    pol = "Rules on the Offer of Securities and Continuing Obligations, Article 65(a)(34): any change in the rights attaching to any class of listed shares."
    client = FakeClient({"elements": [el("65(a)(34)", "not_applicable")]},
                        {"elements": [{"id": "65(a)(34)", "found": False, "page": None, "quote": "", "note": "no"}]})
    r = evaluate_requirement(client, "POL-01", "t", split_elements("POL-01", pol), "disclosure_and_insider_policies", PAGES)
    assert [(e.verdict, e.changed_by) for e in r.elements] == [("not_shown", "scope check")]


def test_chk049_guidance_treats_a_review_in_progress_as_a_missing_part():
    from app.ai.guidance import guidance_for

    text = guidance_for("CHK-049")
    assert "neither audited nor reviewed break it" in text and "still in progress are a part not yet shown" in text
    assert not any(s in text for s in ("Met", "Partially", "Insufficient"))


def test_recheck_exemptions_do_not_cover_an_element_that_is_itself_the_rule():
    from app.ai.prompts import PROMPT_VERSION, RECHECK_PROMPT, SYSTEM_PROMPT

    assert PROMPT_VERSION == "v11.4"
    assert "details INSIDE an element" in RECHECK_PROMPT
    assert "whose holdings count towards it" in RECHECK_PROMPT and "absence is a reason for found: false" in RECHECK_PROMPT
    assert "details INSIDE an element" not in SYSTEM_PROMPT  # v11.4 changes the re-check only


def test_reformatted_ids_still_match():
    client = FakeClient({"elements": [el("Article 16(2)", "covered", "The Board consists of seven (7) members.", 10),
                                      el(" 16 (3) ", "covered", "Omar Abdulaziz Al-Harbi is independent.", 10)]})
    r = evaluate_requirement(client, "CG-01", "t", split_elements("CG-01", TWO), "board_information", PAGES)
    assert r.status == "Met" and len(client.calls) == 1


def test_quote_joining_two_passages_of_one_page():
    from app.ai.evaluator import find_quote
    pages = [(5, "Since 2012 the Company has made furniture in Riyadh. It has 23 showrooms. There has been no change in the principal activity.")]
    assert find_quote("Since 2012 the Company has made furniture in Riyadh. There has been no change in the principal activity.", pages, 5) == 5
    assert find_quote("Since 2012 the Company has made furniture in Riyadh. There has been a change in the principal activity.", pages, 5) is None


def test_out_of_scope_clause_is_removed():
    reg = ("Rules on the Offer of Securities and Continuing Obligations, Article 65(a)(5): any changes in the composition of the "
           "directors, the audit committee or to CEO\u2019s position of the issuer, and in case the issuer is a special purposes "
           "entity, any changes in the composition of the directors of the sponsor;")
    (e,) = split_elements("POL-01", reg)
    assert "special purposes" not in e.text and e.text.endswith("of the issuer;") and not e.scope_terms


def test_missing_in_a_document_on_another_topic_is_not_shown():
    client = FakeClient({"document_title": "Disclosure Policy", "topic_document": False,
                         "elements": [el("16(2)", "missing"), el("16(3)", "missing")]},
                        {"elements": [{"id": "16(2)", "found": False, "page": None, "quote": "", "note": "no"},
                                      {"id": "16(3)", "found": False, "page": None, "quote": "", "note": "no"}]})
    r = evaluate_requirement(client, "CG-01", "t", split_elements("CG-01", TWO), "board_information", PAGES)
    assert {e.id: (e.verdict, e.changed_by) for e in r.elements} == {"16(2)": ("not_shown", "topic check"),
                                                                     "16(3)": ("not_shown", "topic check")}
    assert r.status == "Insufficient Evidence"


def test_recheck_receives_the_first_notes():
    client = FakeClient({"document_title": "Board", "topic_document": True,
                         "elements": [el("16(2)", "partly", "The Board consists of seven (7) members.", 10, note="no resolution"),
                                      el("16(3)", "covered", "Omar Abdulaziz Al-Harbi is independent.", 10)]},
                        {"elements": [{"id": "16(2)", "found": False, "page": None, "quote": "", "note": "no"}]})
    evaluate_requirement(client, "CG-01", "t", split_elements("CG-01", TWO), "board_information", PAGES)
    assert "Reviewer's note: no resolution" in client.calls[1]["input"]


# Arabic quote check fallback (v11.1). The page text below is copied from the Nibras hold-out, as PyMuPDF extracts it:
# the number and its brackets moved, and the sentence was split across lines in a different order.
ARABIC_PAGE = ("ة لمدة ال تزيد على7( يتولى إدارة الشركة مجلس إدارة مؤلف من\n"
               "سنوات، ويجوز إعادة انتخابهم. واستثنا ًء من ذلك، يعين المساهمون أول مجلس إدارة لمدة ثالث سنوات تبدأ من\n"
               ") سبعة أعضاء تنتخبهم الجمعية العامة العادية")


def test_arabic_quote_in_reading_order_is_found():
    from app.ai.evaluator import find_quote
    quote = "يتولى إدارة الشركة مجلس إدارة مؤلف من (7) سبعة أعضاء تنتخبهم الجمعية العامة العادية"
    assert find_quote(quote, [(6, ARABIC_PAGE)], 6) == 6


def test_arabic_quote_with_a_changed_word_or_number_is_rejected():
    from app.ai.evaluator import find_quote
    changed_word = "يتولى إدارة الشركة مجلس إدارة مؤلف من (7) تسعة أعضاء تنتخبهم الجمعية العامة العادية"
    changed_number = "يتولى إدارة الشركة مجلس إدارة مؤلف من (9) سبعة أعضاء تنتخبهم الجمعية العامة العادية"
    negated = "لا يتولى إدارة الشركة مجلس إدارة مؤلف من (7) سبعة أعضاء تنتخبهم الجمعية العامة العادية"
    for quote in (changed_word, changed_number, negated):
        assert find_quote(quote, [(6, ARABIC_PAGE)], 6) is None, quote


def test_english_quotes_never_use_the_arabic_fallback():
    from app.ai.evaluator import find_quote
    page = "The Board consists of seven (7) members, of whom two are independent."
    assert find_quote("The Board consists of seven (7) members", [(1, page)], 1) == 1
    # punctuation and the number moved: an English quote must still match as written
    assert find_quote("The Board consists of seven members (7)", [(1, page)], 1) is None


def test_majority_status_keeps_the_most_common_and_breaks_ties_cautiously():
    from app.ai.majority import majority_status
    assert majority_status(["Met", "Partially Met", "Partially Met"]) == "Partially Met"
    assert majority_status(["Met", "Met", "Not Met"]) == "Met"
    assert majority_status(["Met", "Partially Met", "Not Met"]) == "Not Met"


def test_majority_runs_three_times_and_returns_a_run_with_the_majority_status(monkeypatch):
    import app.ai.majority as m

    answers = iter(["Met", "Partially Met", "Partially Met"])

    def fake(client, *args, **kwargs):
        s = next(answers)
        return SimpleNamespace(status=s, input_tokens=10, cached_tokens=1, output_tokens=2, cost_usd=0.01,
                               notes=[], gap="" if s == "Met" else "gap")

    monkeypatch.setattr(m, "evaluate_requirement", fake)
    monkeypatch.setattr(m, "replace", lambda obj, **kw: SimpleNamespace(**{**vars(obj), **kw}))
    r = m.evaluate_requirement_majority(None, "CHK-020", runs=3)
    assert r.status == "Partially Met" and r.gap == "gap"
    assert r.input_tokens == 30 and round(r.cost_usd, 2) == 0.03
    assert r.notes[-1].startswith("Majority of 3 runs:")


class FakeClaudeClient:
    """Stands in for anthropic.Anthropic: messages.stream(...) yields queued JSON answers."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []
        self.messages = SimpleNamespace(stream=self._stream)

    def _stream(self, **kwargs):
        self.calls.append(kwargs)
        text = json.dumps(self.answers.pop(0))
        message = SimpleNamespace(
            stop_reason="end_turn", content=[SimpleNamespace(type="thinking"), SimpleNamespace(type="text", text=text)],
            usage=SimpleNamespace(input_tokens=100, cache_read_input_tokens=50, cache_creation_input_tokens=0,
                                  output_tokens=20))

        class Ctx:
            def __enter__(self_inner):
                return SimpleNamespace(get_final_message=lambda: message)

            def __exit__(self_inner, *exc):
                return False
        return Ctx()


def test_claude_model_gets_the_same_prompt_schema_and_effort():
    from app.ai.prompts import OUTPUT_SCHEMA, SYSTEM_PROMPT
    elements = split_elements("CHK-T", "The issuer must have audited financial statements.")
    page = "The audited financial statements for 2025 were approved."
    answer = {"document_title": "FS", "topic_document": True,
              "elements": [{"id": e.id, "verdict": "covered", "page": 1, "quote": "audited financial statements for 2025",
                            "note": "n"} for e in elements if e.role == "element"]}
    client = FakeClaudeClient(answer)
    r = evaluate_requirement(client, "CHK-T", "Audited statements", elements, "financial_statements",
                             [(1, page)], model="claude-sonnet-5-5")
    call = client.calls[0]
    assert call["system"][0]["text"] == SYSTEM_PROMPT
    assert call["output_config"] == {"effort": "medium", "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}}
    assert r.status == "Met" and r.input_tokens == 150 and r.cached_tokens == 50


def test_openai_calls_are_not_stored():
    """Company documents are confidential: every OpenAI call is sent with store=False."""
    client = FakeClient({"document_title": "Policy", "topic_document": True, "elements": [el(e.id, "not_shown") for e in split_elements("X-1", "Article 1: The company shall keep a register.") if e.role == "element"]},
                        {"elements": []})
    evaluate_requirement(client, checklist_id="X-1", title="t",
                         elements=split_elements("X-1", "Article 1: The company shall keep a register."),
                         document_type="governance_documents", pages=[(1, "Unrelated text.")])
    assert client.calls and all(call.get("store") is False for call in client.calls)
