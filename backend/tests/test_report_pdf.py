"""Tests for the server-side PDF report, its summary and axes sections and the short titles (run from backend/: python -m pytest).

The PDF tests need Chromium (`playwright install chromium`); they are skipped, with the reason, where it is missing.
"""

import re
import sys
from datetime import datetime, timezone

import pymupdf
import pytest

from app.models import Assessment, AssessmentElement, AssessmentResult, Company, Requirement
from app.services import report_pdf
from app.services.report_pdf import build_report_html, report_filename
from app.services.scoring import score_results, severity_for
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


# --- Executive summary and axes (as the report page) -------------------------------------------------------

def visible_text(report_html: str) -> str:
    """The text of the body, tags removed (the style block holds the font, not text)."""
    body = report_html.split("<body>", 1)[1]
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))


def test_summary_and_axes_match_the_report_page(db_factory):
    with db_factory() as db:
        company = Company(name="Co")
        db.add(company)
        db.flush()
        assessment = db.get(Assessment, make_assessment(db, company.id))
        report_html = build_report_html(assessment, "Co")
        text = visible_text(report_html)

        # Expected numbers from the test rows and the scoring rules, not from report_pdf.
        gaps = [(cid, severity_for(status, critical)) for cid, _, critical, status in ROWS
                if severity_for(status, critical)]
        high = sum(sev == "high" for _, sev in gaps)
        kpis = re.findall(r'<div><b><bdi dir="ltr" class="num">(\d+)</bdi></b><span>([^<]+)</span></div>', report_html)
        assert kpis == [("4", "محاور التقييم"), (str(len(gaps)), "فجوات محددة"), (str(high), "فجوات عالية الأهمية"),
                        (str(len(gaps)), "توصيات")]  # every test gap has a recommendation
        score = assessment.overall_score
        assert f'<b><bdi dir="ltr" class="num">{score:g}%</bdi></b><span>درجة الجاهزية</span>' in report_html
        assert "الجاهزية " + {"High": "مرتفعة", "Medium": "متوسطة", "Low": "منخفضة"}[assessment.readiness_level] in text
        # The summary text of GET /assessments/{id}, with Not Met and Insufficient Evidence apart (1 each).
        assert "وغير المستوفاة: 1، والتي لا توجد لها أدلة كافية: 1." in text
        assert "أو التي لا توجد" not in text
        assert assessment.capped_by_critical_item is False and "تنبيه: تم تقييد" not in text

        # Axes in the API's order, each with its weight and score.
        assert "تعرض الأشرطة نتيجة كل محور" in text
        axes = re.findall(r'<strong>([^<]+)</strong><span class="weight">الوزن <bdi dir="ltr" class="num">(\d+)%</bdi>',
                          report_html)
        names = {"ELIGIBILITY": "الأهلية", "DOCS_GOVERNANCE": "المستندات النظامية والحوكمة",
                 "POST_LISTING": "الجاهزية لما بعد الإدراج", "SUBMISSION": "الجاهزية للتعاقد مع المستشارين"}
        assert axes == [(names[g.group], str(g.weight)) for g in assessment.group_scores]
        for g in assessment.group_scores:
            assert f'<span class="axis-value"><bdi dir="ltr" class="num">{g.score:g}%</bdi></span>' in report_html

        # The order of the sections, and the removed dashboard.
        order = [report_html.index(f"<h2>{h}") for h in ("الملخص التنفيذي", "تقييم محاور الجاهزية", "الفجوات", "التوصيات")]
        assert order == sorted(order)
        for removed in ("كيف حُسبت الدرجة؟", "حالة المتطلبات", "المحاور والحالات", "الفجوات حسب الأهمية", "ابدأ بهذه"):
            assert removed not in text, removed


def test_capped_level_shows_the_report_page_warning(db_factory):
    with db_factory() as db:
        company = Company(name="Co")
        db.add(company)
        db.flush()
        assessment = db.get(Assessment, make_assessment(db, company.id))
        next(r for r in assessment.results if r.checklist_id == "CHK-047").status = "Not Met"
        score = score_results(assessment.results)
        assessment.overall_score, assessment.readiness_level = score.overall, score.level
        text = visible_text(build_report_html(assessment, "Co"))
        assert "تنبيه: تم تقييد مستوى الجاهزية بسبب متطلب حرج غير مستوفى." in text
        assert "الجاهزية منخفضة" in text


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
    for expected in ("الملخص التنفيذي", "محاور", "توصيات", "المستقلون", "معلومات", "كافية",
                     "سبعة أعضاء", "Test Co"):
        assert expected in text, expected
    assert any("IBMPlexSansArabic" in name for name in fonts), fonts
    # No sidebar, button or filter text.
    for absent in ("إظهار/إخفاء القائمة", "تنزيل التقرير", "تصفية"):
        assert absent not in text
