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
