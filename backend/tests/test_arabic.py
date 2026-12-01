import json
from types import SimpleNamespace

import pytest

from app.ai import arabic
from app.ai.arabic import arabic_gap, arabic_recommendation, check_translation, terms_in, translate_notes


def test_glossary_terms_are_found_longest_first():
    found = [t["en"] for t in terms_in("The extraordinary general assembly must approve it.")]
    assert found == ["extraordinary general assembly"]  # not also 'general assembly'


def test_authority_is_matched_only_with_a_capital():
    assert [t["en"] for t in terms_in("approved by the Authority")] == ["Authority"]
    assert terms_in("has the authority to sign") == []


def test_official_term_and_numbers_pass():
    english = "The issuer must have working capital for at least 12 months."
    assert check_translation(english, "يجب أن يكون لدى المُصدر رأس مال عامل يكفي مدة 12 شهراً على الأقل.") == []


def test_wrong_term_fails():
    english = "The offeror must obtain all approvals."
    problems = check_translation(english, "يجب على مقدم العرض الحصول على جميع الموافقات.")
    assert any("offeror" in p for p in problems)


def test_missing_or_changed_number_fails():
    english = "Notice must be given 21 days before the meeting."
    assert check_translation(english, "يجب الإشعار قبل الاجتماع بـ 14 يوماً.") == ["number 21 missing"]
    assert check_translation(english, "يجب الإشعار قبل الاجتماع بـ ٢١ يوماً.") == []  # Arabic-Indic digits accepted


def test_prefixed_and_unvowelled_terms_match():
    english = "The policy of the issuer covers the audit committee."
    assert check_translation(english, "تغطي سياسة المصدر لجنة المراجعة.") == []
    assert check_translation(english, "وتغطي سياسةُ للمُصدِر ولجنةِ المراجعة.") == []


def test_no_arabic_is_a_failure():
    assert check_translation("The issuer.", "The issuer.") == ["no Arabic text"]


class FakeClient:
    def __init__(self, answer):
        self.answer, self.calls = answer, []
        self.responses = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(output_text=json.dumps(self.answer))


def test_translate_notes_keeps_only_checked_translations():
    notes = {"1": "The issuer has no audit committee.", "2": "Notice is 7 days, not 21."}
    client = FakeClient({"notes": [{"id": "1", "arabic": "ليس لدى المُصدر لجنة مراجعة."},
                                   {"id": "2", "arabic": "مدة الإشعار سبعة أيام."}]})  # numbers dropped
    out = translate_notes(client, notes, model="gpt-6.1-sol")
    assert out == {"1": "ليس لدى المُصدر لجنة مراجعة."}
    call = client.calls[0]
    assert call["store"] is False
    assert "issuer = المصدر" in call["instructions"] and "audit committee = لجنة المراجعة" in call["instructions"]


def test_arabic_gap_falls_back_to_english_text(monkeypatch):
    monkeypatch.setattr(arabic, "fixed_texts", lambda: {"items": {}, "elements": {
        "CG-09|81(1)": {"en": "x", "ar": "نص المادة بالعربي"}}})
    elements = [SimpleNamespace(id="81(1)", verdict="partly", note="English note", text="English text"),
                SimpleNamespace(id="81(2)", verdict="covered", note="", text="t"),
                SimpleNamespace(id="81(3)", verdict="missing", note="Missing note", text="Other English text")]
    gap = arabic_gap("CG-09", elements, {"81(1)": "ملاحظة"})
    assert gap.splitlines() == [
        "المادة 81(1) (مستوفاة جزئياً): ملاحظة نص النظام: «نص المادة بالعربي»",
        "المادة 81(3) (غير مذكورة في المستند): Missing note نص النظام: «Other English text»",
    ]


def test_arabic_recommendation():
    assert arabic_recommendation("Met", []) == ""
    assert arabic_recommendation("Partially Met", ["81(1)", "81(3)"]).endswith("المادة 81(1)، المادة 81(3).")
    assert arabic_recommendation("Insufficient Evidence", []).startswith("يُرجى تقديم")


def test_arabic_result_does_not_change_the_evaluation_and_survives_api_errors():
    from openai import APIConnectionError

    from app.ai.arabic import arabic_result

    class Broken:
        responses = SimpleNamespace(create=lambda **_: (_ for _ in ()).throw(APIConnectionError(request=None)))

    el = SimpleNamespace(id="1", verdict="missing", note="Not in the policy.", text="The policy must cover X.")
    result = SimpleNamespace(status="Not Met", gap="Article 1 ...", recommendation="Amend ...", elements=[el])
    before = dict(vars(result))
    out = arabic_result(Broken(), "POL-01", result)
    assert vars(result) == before
    assert out["status_ar"] == "غير مستوفى" and out["notes_ar"] == {}
    assert "Not in the policy." in out["gap_ar"]  # English note kept when translation fails


def test_internal_item_codes_are_not_numbers_to_keep():
    assert check_translation("Covers the items under parent_check = POL-02.", "تغطي جميع البنود المطلوبة.") == []
    assert check_translation("Notice of 21 days (CHK-020).", "إشعار مدته 14 يوماً.") == ["number 21 missing"]


def test_next_steps_rows_are_the_21_with_advisors_titles_and_all_have_a_reference():
    from scripts.build_arabic_texts import rows

    steps = list(rows(next_steps=True))
    references = json.loads((arabic.DATA / "arabic_reference.json").read_text(encoding="utf-8"))["items"]

    assert len(steps) == 21
    assert {r["required_at"] for r in steps} == {"WITH_ADVISORS"}
    assert all(references.get(r["Checklist ID"]) for r in steps)
    assert not {r["Checklist ID"] for r in steps} & {r["Checklist ID"] for r in rows()}


def test_merge_next_steps_adds_titles_and_never_changes_existing_texts():
    import pytest

    from scripts.build_arabic_texts import merge_next_steps

    existing = {"version": "ar1", "model": "m", "items": {"CHK-020": {"en": "a", "ar": "أ"}},
                "elements": {"CHK-020|35(a)": {"en": "b", "ar": "ب"}}}
    merged = merge_next_steps(existing, {"CHK-026": {"en": "c", "ar": "ج"}}, "ar1.2")

    assert merged["items"] == {"CHK-020": {"en": "a", "ar": "أ"}, "CHK-026": {"en": "c", "ar": "ج"}}
    assert merged["elements"] == existing["elements"]
    assert merged["version"] == "ar1.2" and existing["version"] == "ar1"
    with pytest.raises(ValueError):
        merge_next_steps(existing, {"CHK-020": {"en": "a", "ar": "غير"}}, "ar1.2")


def test_arabic_report_builds_from_recorded_run(tmp_path, monkeypatch):
    import csv
    import sys

    import scripts.arabic_report as report

    test_set = json.loads((report.BACKEND / "data" / "tests" / "holdout5_test_set.json").read_text(encoding="utf-8"))
    case = test_set["cases"][0]
    element = next(iter(case["expected_elements"]))
    run = tmp_path / "run.csv"
    with run.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["test_id", "run", "checklist_id", "expected", "final", "correct", "gap",
                                          "recommendation"])
        w.writeheader()
        w.writerow({"test_id": case["test_id"], "run": 1, "checklist_id": case["checklist_id"],
                    "expected": "Partially Met", "final": "Partially Met", "correct": "True", "gap": "Article ...",
                    "recommendation": "Amend ..."})
    with run.with_name("run_elements.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["test_id", "run", "element", "final", "note"])
        w.writeheader()
        w.writerow({"test_id": case["test_id"], "run": 1, "element": element, "final": "partly",
                    "note": "The issuer has no audit committee."})
    client = FakeClient({"notes": [{"id": element, "arabic": "ليس لدى المُصدر لجنة مراجعة."}]})
    monkeypatch.setattr(report, "make_client", lambda model: client)
    monkeypatch.setattr(sys, "argv", ["x", "--run", str(run), "--test-set", str(tmp_path / "set.json")])
    (tmp_path / "set.json").write_text(json.dumps({"source": "test"}), encoding="utf-8")
    report.main()
    page = run.with_name("run_arabic.html").read_text(encoding="utf-8")
    assert "مستوفى جزئياً" in page and "ليس لدى المُصدر لجنة مراجعة." in page
    assert client.calls[0]["store"] is False


@pytest.mark.parametrize("output_text", [
    "not json",                                   # ValueError (bad JSON)
    "{}",                                         # KeyError (no "notes")
    '{"notes": [{"id": "1"}]}',                   # KeyError (no "arabic")
    '{"notes": [{"id": "1", "arabic": null}]}',   # AttributeError (None.strip)
    None,                                         # TypeError (no output_text)
])
def test_arabic_result_survives_a_reply_that_is_not_the_expected_json(output_text):
    from app.ai.arabic import arabic_result

    class BadReply:
        responses = SimpleNamespace(create=lambda **_: SimpleNamespace(output_text=output_text))

    el = SimpleNamespace(id="1", verdict="missing", note="Not in the policy.", text="The policy must cover X.")
    result = SimpleNamespace(status="Not Met", gap="Article 1 ...", recommendation="Amend ...", elements=[el])
    out = arabic_result(BadReply(), "POL-01", result)
    assert out["notes_ar"] == {}
    assert "Not in the policy." in out["gap_ar"]  # English note kept


def test_arabic_result_does_not_hide_a_bug():
    """Only the API and reply errors are caught; any other exception (a bug) is raised, not hidden."""
    from app.ai.arabic import arabic_result

    class Bug:
        responses = SimpleNamespace(create=lambda **_: (_ for _ in ()).throw(RuntimeError("bug")))

    el = SimpleNamespace(id="1", verdict="missing", note="Not in the policy.", text="The policy must cover X.")
    result = SimpleNamespace(status="Not Met", gap="Article 1 ...", recommendation="Amend ...", elements=[el])
    with pytest.raises(RuntimeError):
        arabic_result(Bug(), "POL-01", result)
