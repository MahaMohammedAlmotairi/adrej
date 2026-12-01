"""Tests for the server-side PDF report, its sections (reference layout) and the short titles (run from backend/: python -m pytest).

The PDF tests need Chromium (`playwright install chromium`); they are skipped, with the reason, where it is missing.
"""

import html
import re
import sys
from datetime import datetime, timezone

import pymupdf
import pytest

from app.models import Assessment, AssessmentDocument, AssessmentElement, AssessmentResult, Company, Requirement
from app.services import report_pdf
from app.services.report_pdf import build_report_html, report_filename
from app.services.scoring import HIGH_THRESHOLD, MEDIUM_THRESHOLD, STATUS_POINTS, score_results, severity_for
from app.services.short_titles import SHORT_TITLE_MAX_WORDS, display_title, fallback_title, short_title_for
from tests.test_document_upload import signed_in_company

QUOTE = "يتكون مجلس الإدارة من سبعة أعضاء منهم أربعة مستقلون"
# (checklist_id, group, critical, status)
ROWS = [
    ("CHK-047", "ELIGIBILITY", True, "Met"),
    ("CHK-048", "ELIGIBILITY", True, "Partially Met"),
    ("CHK-051", "ELIGIBILITY", False, "Insufficient Evidence"),
    ("CHK-093", "DOCS_GOVERNANCE", False, "Met"),
    ("CG-02", "DOCS_GOVERNANCE", False, "Not Met"),
    ("CG-05", "DOCS_GOVERNANCE", False, "Met"),
    ("POL-01", "POST_LISTING", False, "Partially Met"),
    ("CHK-021", "SUBMISSION", False, "Met"),
    ("CHK-205", "SUBMISSION", False, "Not Applicable"),
]


def make_assessment(db, company_id: int, status: str = "completed") -> int:
    for checklist_id, group, critical, _ in ROWS:
        db.add(Requirement(checklist_id=checklist_id, evaluated_by="MODEL", score_group=group, is_critical=critical,
                           condition_text=f"Requirement {checklist_id} text that is long enough to need a short title",
                           source_article_2026="Article 16"))
    db.flush()
    assessment = Assessment(company_id=company_id, status=status,
                            created_at=datetime(2026, 11, 26, 22, 30, tzinfo=timezone.utc))
    for checklist_id, _, _, row_status in ROWS:
        result = AssessmentResult(checklist_id=checklist_id, status=row_status, short_title_ar=short_title_for(checklist_id),
                                  gap="English gap", gap_ar="فجوة بالعربية", recommendation_ar="توصية بالعربية")
        result.requirement = db.get(Requirement, checklist_id)
        if checklist_id == "CG-02":
            result.elements = [AssessmentElement(element_id="16(2)", text="At least two independent directors.",
                                                 verdict="missing", model_verdict="missing", note="Not stated.",
                                                 note_ar="لم يُذكر عدد الأعضاء المستقلين."),
                               AssessmentElement(element_id="16(3)", text="Board list.", verdict="covered",
                                                 model_verdict="covered", document="board.pdf", page=3, quote=QUOTE,
                                                 quote_verified=True)]
        assessment.results.append(result)
    score = score_results(assessment.results)
    assessment.overall_score, assessment.readiness_level = score.overall, score.level
    db.add(assessment)
    db.commit()
    return assessment.id


# --- Report content (HTML built from the saved assessment) -------------------------------------------------------

NOW = datetime(2026, 11, 26, 22, 30, tzinfo=timezone.utc)  # 27 November in Riyadh
HEADINGS = ["المحتويات", "1. الملخص التنفيذي", "2. نطاق التقييم والمنهجية", "3. نتائج التقييم",
            "4. الملاحظات التفصيلية", "5. خارطة الطريق", "ملحق أ: مصفوفة الامتثال", "ملحق ب: المستندات المقدمة",
            "إخلاء المسؤولية"]


def visible_text(report_html: str) -> str:
    """The text of the body (or of a fragment), tags removed; the style block holds the font, not text."""
    body = report_html.split("<body>", 1)[-1]
    body = re.sub(r"</?(bdi|span|b)\b[^>]*>", "", body)  # inline tags: no space, as the page shows them
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body)))


def section(report_html: str, heading: str) -> str:
    """The HTML of one chapter: from its <h1> to the next chapter."""
    start = report_html.index(f"<h1>{heading}</h1>")
    end = report_html.find('<section class="chapter">', start)
    return report_html[start:end if end != -1 else None]


def built(db_factory, change=None):
    """A report of the test rows (company "Co"), with an optional change to the assessment before it is built."""
    db = db_factory()
    company = Company(name="Co", legal_form="LLC", market="Main")
    db.add(company)
    db.flush()
    assessment = db.get(Assessment, make_assessment(db, company.id))
    if change:
        change(db, assessment)
        score = score_results(assessment.results)
        assessment.overall_score, assessment.readiness_level = score.overall, score.level
    return db, assessment, build_report_html(assessment, "Co", now=NOW)


def expected_gaps():
    """(checklist_id, severity) of the test rows, worked out from the scoring rules, not from report_pdf."""
    rows = [(cid, group, severity_for(status, critical)) for cid, group, critical, status in ROWS]
    weight = {"ELIGIBILITY": 0, "DOCS_GOVERNANCE": 1, "POST_LISTING": 2, "SUBMISSION": 3}
    gaps = [(cid, group, sev) for cid, group, sev in rows if sev]
    return [(cid, sev) for cid, group, sev in sorted(gaps, key=lambda g: (g[2] != "high", weight[g[1]]))]


def test_sections_follow_the_reference_order_and_the_cover_has_the_real_data(db_factory):
    db, assessment, report_html = built(db_factory)
    with db:
        text = visible_text(report_html)
        positions = [report_html.index(f"<h1>{h}</h1>") for h in HEADINGS]
        assert positions == sorted(positions)
        assert report_html.index('class="cover"') < positions[0]
        cover = report_html[report_html.index('class="cover"'):positions[0]]
        assert "Co" in cover and "27 نوفمبر 2026" in cover  # report date in Riyadh time
        assert f"ADR-2026-{assessment.id:04d}" in cover
        # Regulations named from the requirements' codes: ROSCO (CHK, POL), Listing Rules (none here), CG.
        assert "قواعد طرح الأوراق المالية والالتزامات المستمرة" in cover and "لائحة حوكمة الشركات" in cover
        assert "قواعد الإدراج" not in cover
        assert "سري" in cover and "@bottom-left" in report_html  # the confidentiality footer on every page
        for placeholder in ("[هنا", "هنا تظهر", "يُرجى تعديل المستندات"):
            assert placeholder not in text, placeholder


def test_executive_summary_and_results_use_the_scoring_rules(db_factory):
    db, assessment, report_html = built(db_factory)
    with db:
        summary = visible_text(section(report_html, "1. الملخص التنفيذي"))
        level = {"High": "مرتفعة", "Medium": "متوسطة", "Low": "منخفضة"}[assessment.readiness_level]
        assert f"وهي جاهزية {level}" in summary  # never «جاهزية مرتفع»
        scored = [r for r in ROWS if r[3] in STATUS_POINTS]
        met = sum(r[3] == "Met" for r in scored)
        kpis = section(report_html, "1. الملخص التنفيذي")
        number = lambda n: f'<bdi dir="ltr" class="num">{n}</bdi>'  # noqa: E731
        assert f"<b>{number(met)} من {number(len(scored))}</b><span>شروط مستوفاة</span>" in kpis
        gaps = expected_gaps()
        high = [cid for cid, sev in gaps if sev == "high"]
        assert f"<b>{number(len(high))}</b><span>ملاحظات عالية الأولوية</span>" in kpis
        # Strengths: the highest axis, the critical rows that are Met (CHK-047). Highlights: the high gaps.
        best = max((g for g in assessment.group_scores if g.score is not None), key=lambda g: g.score)
        assert f"أعلى المحاور: {report_pdf.GROUP_LABEL[best.group]} ({best.score:g}%)" in summary
        titles = {r.checklist_id: r.short_title for r in assessment.results}
        assert f"{titles['CHK-047']}: مستوفى" in summary
        highlights = summary.split("أبرز الملاحظات", 1)[1].split("التوصية العامة", 1)[0]
        assert [cid for cid in titles if titles[cid] in highlights] == [cid for cid in titles if cid in high]
        assert f"معالجة الملاحظات عالية الأولوية ({len(high)})" in summary

        scope = visible_text(section(report_html, "2. نطاق التقييم والمنهجية"))
        # Points read from scoring.py, Not Met and Insufficient Evidence on rows of their own.
        for status, points in STATUS_POINTS.items():
            assert f"{report_pdf.STATUS_LABEL[status]} {points:g}" in scope
        assert f"{HIGH_THRESHOLD}% فأكثر" in scope and f"أقل من {MEDIUM_THRESHOLD}%" in scope
        assert "مجموع (درجة المحور × وزنه) ÷ مجموع أوزان المحاور المحتسبة" in scope
        assert "«غير مستوفى» أو «لا توجد أدلة كافية»" in scope  # the cap, from CAPPING_STATUSES
        assert "غير مستوفى / لا توجد" not in report_html and "بلا أدلة" not in report_html

        results = section(report_html, "3. نتائج التقييم")
        for g in assessment.group_scores:
            assert f'{report_pdf.GROUP_LABEL[g.group]}</td><td><bdi dir="ltr" class="num">{g.weight}%</bdi>' in results
            assert f'<b><bdi dir="ltr" class="num">{g.score:g}%</bdi></b>' in results
        # Distribution: one column per status, Not Met and Insufficient Evidence apart.
        head = re.findall(r"<th>([^<]+)</th>", results.split("3.3 توزيع الحالات", 1)[1])
        cells = re.findall(r'<td><bdi dir="ltr" class="num">(\d+)</bdi></td>',
                           results.split("3.3 توزيع الحالات", 1)[1])
        counts = {report_pdf.STATUS_LABEL[s]: sum(r[3] == s for r in ROWS) for s in report_pdf.STATUS_LABEL}
        assert head == ["مستوفى", "مستوفى جزئيًا", "غير مستوفى", "لا توجد أدلة كافية", "لا ينطبق"]
        assert [int(c) for c in cells] == [counts[h] for h in head]


def test_findings_show_the_verdicts_notes_evidence_and_real_recommendation(db_factory):
    db, assessment, report_html = built(db_factory)
    with db:
        findings = section(report_html, "4. الملاحظات التفصيلية")
        titles = re.findall(r'<span class="n">الملاحظة <bdi dir="ltr" class="num">(\d+)</bdi></span><b>([^<]+)</b>',
                            findings)
        by_id = {r.checklist_id: r.short_title for r in assessment.results}
        assert [t for _, t in titles] == [html.escape(by_id[cid], quote=True) for cid, _ in expected_gaps()]
        cg02 = findings[findings.index(html.escape(by_id["CG-02"], quote=True)):]
        cg02 = cg02[:cg02.index('<div class="finding') if '<div class="finding' in cg02 else None]
        text = visible_text(cg02)
        assert "الفقرة 16(2) (غير مذكورة في المستند)" in text
        assert "لم يُذكر عدد الأعضاء المستقلين." in text  # the model's note in Arabic
        # The covered article's verified quote, with its file and page.
        assert "ما ثبت من المستندات" in text and "board.pdf، صفحة 3" in text and QUOTE in text
        assert "توصية بالعربية" in text  # recommendation_ar
        assert "At least two independent directors." not in text  # the paragraph text is not the gap


def test_roadmap_matrix_and_documents(db_factory):
    def add_next_step_and_document(db, assessment):
        db.add(Requirement(checklist_id="CHK-026", evaluated_by="INFO", required_at="WITH_ADVISORS",
                           condition_text="Appoint a financial advisor", source_article_2026="Article 20"))
        assessment.documents.append(AssessmentDocument(document_type="financial_statements",
                                                       original_name="fs_2025.pdf", page_count=11))
        db.flush()

    db, assessment, report_html = built(db_factory, add_next_step_and_document)
    with db:
        roadmap = visible_text(section(report_html, "5. خارطة الطريق"))
        gaps = expected_gaps()
        first = roadmap.index("المرحلة الأولى: معالجة الملاحظات عالية الأولوية")
        second = roadmap.index("المرحلة الثانية: استكمال الملاحظات متوسطة الأولوية")
        third = roadmap.index("المرحلة الثالثة: بعد تعيين المستشارين (غير مُقيَّمة)")
        assert first < second < third
        for cid, sev in gaps:
            assert first < roadmap.index(f"({cid})") < (second if sev == "high" else third)
        assert "CHK-026" in roadmap[third:] and "ROSCO Article 20" in roadmap[third:]

        matrix = visible_text(section(report_html, "ملحق أ: مصفوفة الامتثال"))
        for cid, _, _, status in ROWS:  # every requirement, including the Not Applicable one
            assert re.search(rf"{re.escape(cid)} .+? {re.escape(report_pdf.STATUS_LABEL[status])}", matrix), cid

        documents = visible_text(section(report_html, "ملحق ب: المستندات المقدمة"))
        assert "القوائم المالية fs_2025.pdf 11" in documents and "المجموع 1 11" in documents


def test_capped_level_names_the_critical_item(db_factory):
    def critical_not_met(db, assessment):
        next(r for r in assessment.results if r.checklist_id == "CHK-047").status = "Not Met"

    db, assessment, report_html = built(db_factory, critical_not_met)
    with db:
        summary = visible_text(section(report_html, "1. الملخص التنفيذي"))
        title = next(r.short_title for r in assessment.results if r.checklist_id == "CHK-047")
        assert "وهي جاهزية منخفضة" in summary
        assert f"لأن الشرط الحرج «{title}» حالته غير مستوفى" in summary
        assert f"معالجة الشرط الحرج «{title}» أولًا" in summary


def test_filename_keeps_the_company_name_and_date_without_invalid_characters():
    created = datetime(2026, 11, 26, 22, 30, tzinfo=timezone.utc)  # 27 November in Riyadh (UTC+3)
    name = report_filename('شركة "الأفق"/للتقنية: <فرع> |1|*?\x07 ', created)
    assert name == "تقرير-الجاهزية-شركة-الأفق-للتقنية-فرع-1-2026-11-27.pdf"
    assert not set('\\/:*?"<>|') & set(name)
    assert report_filename("..", created) == "تقرير-الجاهزية-الشركة-2026-11-27.pdf"


# --- Short titles ------------------------------------------------------------------------------------------------

def test_every_scored_requirement_has_a_valid_short_title():
    from scripts.import_checklist import load_rows

    scored = [r["checklist_id"] for r in load_rows() if (r.get("evaluated_by") or "") != "INFO"]
    titles = {c: short_title_for(c) for c in scored}
    assert all(titles.values()), [c for c, t in titles.items() if not t]
    assert all(len(t.split()) <= SHORT_TITLE_MAX_WORDS for t in titles.values())


def test_short_title_fallback_is_the_start_of_the_regulation_text():
    text = "يجب أن يكون لدى المصدر قوائم مالية مراجعة تغطي السنوات المالية الثلاث السابقة على الأقل"
    expected = " ".join(text.split()[:SHORT_TITLE_MAX_WORDS]) + "…"
    assert fallback_title(text, "CHK-048") == expected
    for bad in (None, "", "   ", "كلمة " * (SHORT_TITLE_MAX_WORDS + 1)):
        assert display_title(bad, text, "CHK-048") == expected
    assert display_title("القوائم المالية المراجعة", text, "CHK-048") == "القوائم المالية المراجعة"
    assert fallback_title(None, "CHK-048") == "CHK-048"


def test_old_assessment_without_stored_titles_uses_the_title_file(client, db_factory):
    """An assessment saved before short titles existed has short_title_ar = NULL on every result."""
    company_id, token = signed_in_company(db_factory, "owner@example.com")
    with db_factory() as db:
        for checklist_id in ("CG-02", "CHK-999"):  # CHK-999: a requirement with no title in data/short_titles.json
            db.add(Requirement(checklist_id=checklist_id, evaluated_by="MODEL", score_group="DOCS_GOVERNANCE",
                               condition_text="Independent directors: at least two or one third of the board, "
                                              "whichever is greater, as required by the regulations"))
        db.flush()
        assessment = Assessment(company_id=company_id, status="completed", overall_score=0.0, readiness_level="Low")
        assessment.results = [
            AssessmentResult(checklist_id="CG-02", status="Not Met", short_title_ar=None),
            AssessmentResult(checklist_id="CHK-999", status="Not Met", short_title_ar=None),
        ]
        db.add(assessment)
        db.commit()
        assessment_id = assessment.id

    body = client.get(f"/assessments/{assessment_id}", headers={"Authorization": f"Bearer {token}"}).json()
    titles = {r["checklist_id"]: r["short_title"] for r in body["results"]}
    assert short_title_for("CG-02") is not None
    assert titles["CG-02"] == short_title_for("CG-02")  # from the file, not the truncated regulation text
    # Not in the file either: the beginning of the regulation text and "…".
    assert short_title_for("CHK-999") is None
    assert titles["CHK-999"] == fallback_title(
        "Independent directors: at least two or one third of the board, whichever is greater, as required by the "
        "regulations", "CHK-999")
    assert titles["CHK-999"].endswith("…")


def test_api_returns_the_short_title_and_the_arabic_paragraph(client, db_factory):
    company_id, token = signed_in_company(db_factory, "owner@example.com")
    with db_factory() as db:
        assessment_id = make_assessment(db, company_id)
    body = client.get(f"/assessments/{assessment_id}", headers={"Authorization": f"Bearer {token}"}).json()
    result = next(r for r in body["results"] if r["checklist_id"] == "CG-02")
    assert result["short_title"] == short_title_for("CG-02")
    assert {"text_ar", "verdict", "quote", "document", "page"} <= set(result["elements"][0])


# --- The PDF endpoint --------------------------------------------------------------------------------------------

def chromium_available() -> bool:
    try:
        report_pdf.render_pdf("<p>x</p>")
        return True
    except report_pdf.ReportEngineError:
        return False


needs_chromium = pytest.mark.skipif(not chromium_available(), reason="Chromium not installed: playwright install chromium")


def test_report_needs_the_owner_and_a_completed_assessment(client, db_factory):
    company_id, token = signed_in_company(db_factory, "owner@example.com")
    _, other_token = signed_in_company(db_factory, "other@example.com")
    with db_factory() as db:
        done = make_assessment(db, company_id)
        running = Assessment(company_id=company_id, status="in_progress")
        db.add(running)
        db.commit()
        running_id = running.id

    other = client.get(f"/assessments/{done}/report.pdf", headers={"Authorization": f"Bearer {other_token}"})
    assert other.status_code == 404
    assert client.get(f"/assessments/{done}/report.pdf").status_code == 401
    not_ready = client.get(f"/assessments/{running_id}/report.pdf", headers={"Authorization": f"Bearer {token}"})
    assert not_ready.status_code == 409 and not_ready.json()["detail"]["code"] == "report_not_ready"


def test_missing_chromium_gives_a_clear_error(client, db_factory, monkeypatch):
    company_id, token = signed_in_company(db_factory, "owner@example.com")
    with db_factory() as db:
        assessment_id = make_assessment(db, company_id)

    def no_browser(html):
        raise report_pdf.ReportEngineError("Executable doesn't exist")

    monkeypatch.setattr("app.routes.assessments.render_pdf", no_browser)
    response = client.get(f"/assessments/{assessment_id}/report.pdf", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 503 and response.json()["detail"]["code"] == "report_engine_unavailable"


def test_missing_playwright_package_gives_the_engine_error(monkeypatch):
    # sys.modules[name] = None makes "import name" raise ImportError, as in a venv without the package.
    for name in ("playwright", "playwright.sync_api"):
        monkeypatch.setitem(sys.modules, name, None)
    with pytest.raises(report_pdf.ReportEngineError, match="playwright is not installed"):
        report_pdf.render_pdf("<p>x</p>")


@needs_chromium
def test_pdf_downloads_with_selectable_arabic_and_the_embedded_font(client, db_factory):
    company_id, token = signed_in_company(db_factory, "owner@example.com")  # company "Test Co"
    with db_factory() as db:
        assessment_id = make_assessment(db, company_id)

    response = client.get(f"/assessments/{assessment_id}/report.pdf", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["cache-control"] == "no-store"
    disposition = response.headers["content-disposition"]
    assert disposition.startswith("attachment;") and "filename*=UTF-8''" in disposition
    assert f'filename="adrej-report-{assessment_id}-2026-11-27.pdf"' in disposition

    with pymupdf.open(stream=response.content, filetype="pdf") as pdf:
        text = "".join(page.get_text() for page in pdf)
        fonts = {font[3] for page in pdf for font in page.get_fonts()}
    # Real text, not an image. PyMuPDF (like Chrome's PDFium) misorders letters inside a few Arabic ligatures and
    # around diacritics, so the check uses words without them (see backend README, "PDF report").
    for expected in ("الملخص التنفيذي", "نطاق التقييم", "نتائج التقييم", "خارطة الطريق", "مصفوفة",
                     "المستندات المقدمة", "أدلة كافية", "سبعة أعضاء", "Test Co", f"ADR-2026-{assessment_id:04d}"):
        assert expected in text, expected
    assert any("IBMPlexSansArabic" in name for name in fonts), fonts
    # No sidebar, button or filter text.
    for absent in ("إظهار/إخفاء القائمة", "تنزيل التقرير", "تصفية"):
        assert absent not in text


# --- English report (the report follows the interface language) ----------------------------------------------------

ARABIC_LETTERS = re.compile(r"[؀-ۿ]")
HEADINGS_EN = ["Contents", "1. Executive summary", "2. Scope and methodology", "3. Assessment results",
               "4. Detailed findings", "5. Roadmap", "Appendix A: Compliance matrix",
               "Appendix B: Submitted documents", "Disclaimer"]


def built_en(db_factory):
    db = db_factory()
    company = Company(name="Co", legal_form="LLC", market="Main")
    db.add(company)
    db.flush()
    assessment = db.get(Assessment, make_assessment(db, company.id))
    return db, assessment, build_report_html(assessment, "Co", now=NOW, language="en")


def test_english_report_has_the_same_sections_left_to_right_and_no_arabic_text(db_factory):
    db, _, report_html = built_en(db_factory)
    with db:
        assert '<html lang="en" dir="ltr">' in report_html
        assert "direction: ltr" in report_html and "Adrej · Confidential" in report_html
        text = visible_text(report_html)
        positions = [text.index(h) for h in HEADINGS_EN]
        assert positions == sorted(positions)
        # Every fixed text and every result text is English; the test data has no Arabic company name or file name,
        # and the only Arabic in it is the Arabic version of the results (gap_ar, note_ar, recommendation_ar) and the
        # verified quote (the company's own words, shown as written).
        assert not ARABIC_LETTERS.search(text.replace(QUOTE, "")), ARABIC_LETTERS.findall(text.replace(QUOTE, ""))[:20]
        assert "27 November 2026" in text and "ADR-2026-" in text


def test_english_report_uses_the_english_results_and_the_same_numbers(db_factory):
    db, assessment, report_html = built_en(db_factory)
    with db:
        arabic_html = build_report_html(assessment, "Co", now=NOW)
        findings = visible_text(section(report_html, "4. Detailed findings"))
        # Rows without articles show their English gap (gap), never the Arabic one (gap_ar); CG-02 shows the English
        # note of each article.
        assert "English gap" in findings and "فجوة بالعربية" not in findings
        assert "Not stated." in findings and "(Not mentioned in the document)" in findings
        assert "Not Met" in findings and "Partially Met" in findings
        # The same numbers in both languages: the score and every percentage in the results chapter.
        def percentages(fragment: str) -> list[str]:
            return re.findall(r"\d+(?:\.\d+)?%", fragment)

        assert percentages(section(report_html, "3. Assessment results")) == percentages(
            section(arabic_html, "3. نتائج التقييم"))
        # The Arabic report is unchanged by the English one (the language is per report, not global).
        assert '<html lang="ar" dir="rtl">' in arabic_html and "1. الملخص التنفيذي" in arabic_html


def test_english_summary_says_what_the_arabic_one_says(db_factory):
    from app.services.report import summary_for

    db, assessment, _ = built_en(db_factory)
    with db:
        english, arabic = summary_for(assessment, "en"), summary_for(assessment)
        assert english.startswith(f"Readiness score {assessment.overall_score:g}%, {assessment.readiness_level} level.")
        assert not ARABIC_LETTERS.search(english)
        assert re.findall(r"\d+(?:\.\d+)?", english) == re.findall(r"\d+(?:\.\d+)?", arabic)


def test_english_filename_and_the_language_parameter(client, db_factory, monkeypatch):
    created = datetime(2026, 11, 26, 22, 30, tzinfo=timezone.utc)
    assert report_filename("Co: A/B", created, "en") == "Readiness-Report-Co-A-B-2026-11-27.pdf"
    assert report_filename("..", created, "en") == "Readiness-Report-Company-2026-11-27.pdf"

    company_id, token = signed_in_company(db_factory, "owner@example.com")
    with db_factory() as db:
        assessment_id = make_assessment(db, company_id)
    seen = []
    monkeypatch.setattr("app.routes.assessments.render_pdf", lambda h: seen.append(h) or b"%PDF-1.7 test")
    headers = {"Authorization": f"Bearer {token}"}
    en = client.get(f"/assessments/{assessment_id}/report.pdf?lang=en", headers=headers)
    assert en.status_code == 200 and 'lang="en"' in seen[-1]
    assert "Readiness-Report-" in en.headers["content-disposition"]
    default = client.get(f"/assessments/{assessment_id}/report.pdf", headers=headers)
    assert default.status_code == 200 and 'lang="ar"' in seen[-1]
    assert client.get(f"/assessments/{assessment_id}/report.pdf?lang=fr", headers=headers).status_code == 422
    body = client.get(f"/assessments/{assessment_id}", headers=headers).json()
    assert body["summary_en"].startswith("Readiness score") and body["summary"].startswith("درجة الجاهزية")
