"""The readiness report as a PDF file, generated on the server with Playwright (headless Chromium).

The HTML is built here from the saved assessment (the same data GET /assessments/{id} returns) and printed by
Chromium, so the Arabic text is real, selectable text with the IBM Plex Sans Arabic font embedded (inline data URI,
from app/assets/fonts). The PDF is made in memory and returned; it is never written to disk, and no document text is
logged. The page runs with JavaScript disabled and every network request blocked: nothing is loaded from outside.

Layout and section order follow the design reference (the consulting-style mock-up, report_reference.pdf): cover, contents,
1. executive summary, 2. scope and methodology, 3. results, 4. detailed findings, 5. roadmap, appendix A (every
requirement), appendix B (submitted documents), disclaimer. Every number comes from the saved assessment; the
points, level thresholds and critical-item cap are read from app.services.scoring. The texts that are not data are
fixed templates chosen by documented rules (strengths(), highlights(), general_recommendation(), roadmap_html());
nothing is written by a model here. The page footer («أدرج · سري», page / pages) is drawn by CSS @page margin boxes
in the embedded font (Playwright's footer template cannot load it and would show boxes for Arabic).

Two languages (2026-12-01): the report follows the interface language. Arabic ("ar", the default) uses the Arabic
texts of the results (title_ar, gap_ar, note_ar, recommendation_ar, short titles); English ("en") uses the English
ones the evaluation itself wrote (title, gap, note, recommendation) and the backend's status names, left to right.
Every fixed text below is written in both languages side by side, t("عربي", "English"); the numbers, rules and
layout are the same in both.
"""

import base64
import html
import re
import unicodedata
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

from app.models import Assessment, AssessmentResult, utc_now
from app.services.scoring import CAPPING_STATUSES, GROUP_WEIGHTS, HIGH_THRESHOLD, MEDIUM_THRESHOLD, STATUS_POINTS

LANGUAGES = ("ar", "en")
# The report's language while one report is built (build_report_html sets it; each request has its own context).
_language: ContextVar[str] = ContextVar("report_language", default="ar")


def t(arabic: str, english: str) -> str:
    """The fixed text in the language of the report being built."""
    return english if _language.get() == "en" else arabic


def is_en() -> bool:
    return _language.get() == "en"


FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
# Saudi Arabia has no daylight saving time: UTC+3 all year (no tz database needed, which Windows lacks).
RIYADH = timezone(timedelta(hours=3))

# "Not Met" and "Insufficient Evidence" stay separate: missing evidence is not proof of non-compliance.
STATUS_LABEL_AR = {
    "Met": "مستوفى",
    "Partially Met": "مستوفى جزئيًا",
    "Not Met": "غير مستوفى",
    "Insufficient Evidence": "لا توجد أدلة كافية",
    "Not Applicable": "لا ينطبق",
    "Pending AI Review": "بانتظار التقييم",
}
# The backend's own status names (CLAUDE.md, Scoring), as the English interface shows them.
STATUS_LABEL_EN = {
    "Met": "Met",
    "Partially Met": "Partially Met",
    "Not Met": "Not Met",
    "Insufficient Evidence": "Insufficient Evidence",
    "Not Applicable": "Not Applicable",
    "Pending AI Review": "Pending evaluation",
}
STATUS_CLASS = {
    "Met": "met",
    "Partially Met": "partial",
    "Not Met": "notmet",
    "Insufficient Evidence": "insufficient",
    "Not Applicable": "neutral",
    "Pending AI Review": "neutral",
}
GROUP_LABEL_AR = {
    "ELIGIBILITY": "الأهلية",
    "DOCS_GOVERNANCE": "المستندات النظامية والحوكمة",
    "POST_LISTING": "الجاهزية لما بعد الإدراج",
    "SUBMISSION": "الجاهزية للتعاقد مع المستشارين",
}
GROUP_LABEL_EN = {  # analysis-app/src/config/strings.en.ts, analysis.groups
    "ELIGIBILITY": "Eligibility",
    "DOCS_GOVERNANCE": "Constitutional Documents and Governance",
    "POST_LISTING": "Post-Listing Readiness",
    "SUBMISSION": "Readiness to Engage Advisors",
}
SEVERITIES = ["high", "medium", "low"]
SEVERITY_LABEL_AR = {"high": "عالية", "medium": "متوسطة", "low": "منخفضة"}
SEVERITY_LABEL_EN = {"high": "High", "medium": "Medium", "low": "Low"}
# As the report page: «الجاهزية مرتفعة».
LEVEL_LABEL_AR = {"High": "مرتفعة", "Medium": "متوسطة", "Low": "منخفضة"}
LEVEL_LABEL_EN = {"High": "High", "Medium": "Medium", "Low": "Low"}
VERDICT_LABEL_AR = {
    "covered": "مستوفاة",
    "partly": "مستوفاة جزئيًا",
    "violated": "غير مستوفاة",
    "missing": "غير مذكورة في المستند",
    "not_shown": "لم تظهر في الصفحات المرفوعة",
    "not_applicable": "لا تنطبق",
}
VERDICT_LABEL_EN = {  # analysis-app/src/config/strings.en.ts, verdicts
    "covered": "Met",
    "partly": "Partially met",
    "violated": "Not met",
    "missing": "Not mentioned in the document",
    "not_shown": "Not shown in the uploaded pages",
    "not_applicable": "Not applicable",
}
VERDICT_CLASS = {
    "covered": "met",
    "partly": "partial",
    "violated": "notmet",
    "missing": "notmet",
    "not_shown": "insufficient",
    "not_applicable": "neutral",
}


# The Arabic names under their original names, for code and tests that read them directly.
STATUS_LABEL, GROUP_LABEL, SEVERITY_LABEL, LEVEL_LABEL, VERDICT_LABEL = (
    STATUS_LABEL_AR, GROUP_LABEL_AR, SEVERITY_LABEL_AR, LEVEL_LABEL_AR, VERDICT_LABEL_AR)


def status_label() -> dict[str, str]:
    return STATUS_LABEL_EN if is_en() else STATUS_LABEL_AR


def group_label(group: str | None, empty: str = "—") -> str:
    labels = GROUP_LABEL_EN if is_en() else GROUP_LABEL_AR
    return labels.get(group or "", group or empty)


def severity_label(severity: str) -> str:
    return (SEVERITY_LABEL_EN if is_en() else SEVERITY_LABEL_AR)[severity]


def level_label(level: str | None) -> str:
    return (LEVEL_LABEL_EN if is_en() else LEVEL_LABEL_AR).get(level or "", "—")


def verdict_label(verdict: str) -> str:
    return (VERDICT_LABEL_EN if is_en() else VERDICT_LABEL_AR).get(verdict, verdict)


def join(items) -> str:
    """A list in the report's language: «أ، ب» or "a, b"."""
    return t("، ", ", ").join(items)


class ReportEngineError(Exception):
    """Chromium could not be started (for example `playwright install chromium` was not run)."""


# --- Numbers -----------------------------------------------------------------------------------------------------

def number(value: float) -> str:
    """80.0 -> "80", 2.5 -> "2.5". Scores arrive as whole numbers (rounded once in scoring.py); the one
    decimal is for earned points (halves) and assessments saved before the scores were whole numbers."""
    rounded = round(value, 1)
    return str(int(rounded)) if rounded == int(rounded) else f"{rounded:.1f}"


def percent(value: float) -> str:
    """A percentage isolated left-to-right, so RTL text shows "35%" and never "%35"."""
    return f'<bdi dir="ltr" class="num">{number(value)}%</bdi>'


def num(value: float | int | str) -> str:
    return f'<bdi dir="ltr" class="num">{value if isinstance(value, str) else number(value)}</bdi>'


def group_order(group: str | None) -> tuple[int, int]:
    """Heavier axes first; equal weights keep the scoring order."""
    groups = list(GROUP_WEIGHTS)
    return (-GROUP_WEIGHTS.get(group or "", 0), groups.index(group) if group in groups else len(groups))


def gap_sort_key(result: AssessmentResult, position: dict[str, int]) -> tuple:
    """Severity first, then the axis weight, then the checklist order."""
    return (SEVERITIES.index(result.severity), *group_order(result.score_group), position[result.checklist_id])


# --- File name ---------------------------------------------------------------------------------------------------

_INVALID_FILENAME = re.compile(r'[\\/:*?"<>|\x00-\x1f\x7f]')


def report_filename(company_name: str, created_at: datetime, language: str = "ar") -> str:
    """تقرير-الجاهزية-<company>-<YYYY-MM-DD>.pdf (English: Readiness-Report-<company>-<YYYY-MM-DD>.pdf): no character
    Windows, macOS or Linux refuses, no path parts."""
    name = unicodedata.normalize("NFC", company_name or "")
    name = "".join(c for c in name if unicodedata.category(c)[0] != "C")  # control and format characters
    name = _INVALID_FILENAME.sub(" ", name)
    name = re.sub(r"\s+", "-", name.strip()).strip(".-")[:60].strip(".-") or ("Company" if language == "en" else "الشركة")
    day = created_at.astimezone(RIYADH).strftime("%Y-%m-%d")
    if language == "en":
        return f"Readiness-Report-{name}-{day}.pdf"
    return f"تقرير-الجاهزية-{name}-{day}.pdf"


def ascii_filename(assessment_id: int, created_at: datetime) -> str:
    """The plain filename= for clients that ignore filename* (RFC 6266)."""
    return f"adrej-report-{assessment_id}-{created_at.astimezone(RIYADH).strftime('%Y-%m-%d')}.pdf"


# --- HTML --------------------------------------------------------------------------------------------------------

def e(text: str | None) -> str:
    return html.escape(text or "", quote=True)


@lru_cache(maxsize=1)
def font_faces() -> str:
    faces = []
    for weight, file in ((400, "IBMPlexSansArabic-Regular.ttf"), (600, "IBMPlexSansArabic-SemiBold.ttf")):
        data = base64.b64encode((FONTS / file).read_bytes()).decode("ascii")
        faces.append(
            "@font-face { font-family: 'IBM Plex Sans Arabic'; font-weight: %d; font-style: normal; "
            "src: url(data:font/ttf;base64,%s) format('truetype'); }" % (weight, data)
        )
    return "\n".join(faces)


CSS = """
@page { size: A4; margin: 16mm 16mm 18mm;
  @bottom-left { content: "__FOOTER__"; font-family: 'IBM Plex Sans Arabic'; font-size: 8px; color: #5b6b8c;
                 direction: __DIR__; unicode-bidi: isolate; }
  @bottom-right { content: counter(page) " / " counter(pages); font-family: 'IBM Plex Sans Arabic'; font-size: 8px;
                  color: #5b6b8c; direction: ltr; } }
/* The cover is full width: its own margins, the footer kept inside the page edges. */
@page cover { margin: 0 0 18mm 0;
  @bottom-left { padding-left: 16mm; } @bottom-right { padding-right: 16mm; } }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; font-family: 'IBM Plex Sans Arabic', sans-serif; font-size: 12.5px; line-height: 1.75;
       color: #1e293b; direction: rtl; text-align: right; overflow-wrap: anywhere; }
p { margin: 0; }
b, strong, th { font-weight: 600; }
.num { font-variant-numeric: tabular-nums; }
.muted { color: #5b6b8c; }
.ltr { direction: ltr; unicode-bidi: isolate; }

/* Cover */
.cover { page: cover; height: 279mm; display: flex; flex-direction: column; }
.cover-band { background: #0b2545; color: #fff; height: 196mm; padding: 26mm 16mm 18mm; display: flex;
              flex-direction: column; justify-content: space-between; }
.cover-brand { font-size: 26px; font-weight: 600; }
.cover-title { font-size: 34px; font-weight: 600; line-height: 1.35; }
.cover-sub { font-size: 15px; color: #c9d4e5; margin-top: 8px; }
.cover-meta { display: grid; grid-template-columns: 1fr 1fr; gap: 16px 40px; padding: 18mm 16mm 0; }
.cover-meta dt { color: #5b6b8c; font-size: 11.5px; } .cover-meta dd { margin: 2px 0 0; font-size: 14px; }
.cover-note { margin: auto 16mm 0; padding-top: 10px; border-top: 1px solid #dfe3ea; color: #5b6b8c; font-size: 11.5px; }

/* Sections */
.chapter { break-before: page; }
h1 { font-size: 21px; font-weight: 600; color: #0b2545; margin: 0 0 14px; padding-bottom: 8px;
     border-bottom: 2.5px solid #0b2545; break-after: avoid; }
h2 { font-size: 14.5px; font-weight: 600; color: #0b2545; margin: 20px 0 8px; break-after: avoid; }
.lead { margin-bottom: 14px; }
ul.bullets { margin: 0; padding: 0 18px 0 0; } ul.bullets li { margin: 2px 0; break-inside: avoid; }
.toc { list-style: none; margin: 0; padding: 0; }
.toc li { padding: 8px 0; border-bottom: 1px dashed #c8cfdb; }

/* Key figures */
.kpis { display: grid; grid-template-columns: repeat(4, 1fr); border: 1px solid #dfe3ea; margin: 4px 0 6px;
        break-inside: avoid; }
.kpis > div { padding: 10px 12px; } .kpis > div + div { border-right: 1px solid #dfe3ea; }
.kpis b { display: block; font-size: 22px; color: #0b2545; line-height: 1.3; }
.kpis span { color: #5b6b8c; font-size: 11px; }
.callout { background: #f1f4f9; border-right: 4px solid #0b2545; padding: 10px 14px; margin-top: 18px;
           break-inside: avoid; }

/* Tables */
table { width: 100%; border-collapse: collapse; margin: 4px 0 6px; }
th { background: #0b2545; color: #fff; text-align: right; padding: 7px 10px; }
td { padding: 7px 10px; border-bottom: 1px solid #e3e7ee; vertical-align: top; text-align: right; }
tr { break-inside: avoid; }
tr.total td { font-weight: 600; border-top: 1.5px solid #0b2545; }
tr.group td { background: #eef2f7; font-weight: 600; color: #0b2545; }
td.code { font-weight: 600; color: #0b2545; white-space: nowrap; }
td.ref { color: #5b6b8c; font-size: 11px; }
.note { color: #5b6b8c; font-size: 11.5px; margin-top: 6px; }
.pair { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; align-items: start; break-inside: avoid; }
td.status { white-space: nowrap; }

/* Status and priority colours: Not Met and Insufficient Evidence never share a colour. */
.s-met { color: #15803d; font-weight: 600; } .s-partial { color: #b45309; font-weight: 600; }
.s-notmet { color: #b91c1c; font-weight: 600; } .s-insufficient { color: #6d28d9; font-weight: 600; }
.s-neutral { color: #64748b; font-weight: 600; }
.p-high { color: #b91c1c; font-weight: 600; } .p-medium { color: #b45309; font-weight: 600; }
.p-low { color: #64748b; font-weight: 600; }

/* Findings */
.finding { border: 1px solid #dfe3ea; margin: 0 0 16px; break-inside: avoid; }
.finding.long { break-inside: auto; }
.f-head { background: #eef2f7; padding: 8px 12px; border-bottom: 1px solid #dfe3ea; break-after: avoid; }
.f-head .n { color: #5b6b8c; margin-left: 8px; } .f-head b { color: #0b2545; font-size: 13.5px; }
.f-row { display: grid; grid-template-columns: 110px 1fr; border-bottom: 1px solid #e3e7ee; break-inside: avoid; }
.f-row:last-child { border-bottom: 0; }
.f-row.split { grid-template-columns: 110px 1fr 80px 120px; }
.f-row.long { break-inside: auto; }
.f-row > .k { background: #f6f8fb; color: #5b6b8c; padding: 7px 10px; }
.f-row > .v { padding: 7px 12px; }
.articles { list-style: none; margin: 0; padding: 0; }
.articles li { padding: 4px 0; break-inside: avoid; } .articles li + li { border-top: 1px dashed #e3e7ee; }
.quote { unicode-bidi: plaintext; color: #334155; border-right: 3px solid #cbd5e1; padding-right: 10px; margin-top: 3px; }
.disclaimer { margin-top: 26px; }
"""
# The English report reads left to right: the same layout, mirrored (borders and indents on the other side).
CSS_EN = """
body { direction: ltr; text-align: left; }
th, td { text-align: left; }
ul.bullets { padding: 0 0 0 18px; }
.kpis > div + div { border-right: 0; border-left: 1px solid #dfe3ea; }
.callout { border-right: 0; border-left: 4px solid #0b2545; }
.quote { border-right: 0; padding-right: 0; border-left: 3px solid #cbd5e1; padding-left: 10px; }
.f-head .n { margin-left: 0; margin-right: 8px; }
"""


def css() -> str:
    footer, direction = ("Adrej · Confidential", "ltr") if is_en() else ("أدرج · سري", "rtl")
    return CSS.replace("__FOOTER__", footer).replace("__DIR__", direction) + (CSS_EN if is_en() else "")

# Report number shown on the cover: the year of the analysis (Riyadh) and its id.
REPORT_NUMBER = "ADR-{year}-{id:04d}"
MONTHS_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر",
             "ديسمبر"]
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
             "November", "December"]
MARKET_AR = {"Main": "السوق الرئيسية"}
MARKET_EN = {"Main": "the Main Market"}
LEGAL_FORM_AR = {"LLC": "شركة ذات مسؤولية محدودة", "JSC": "شركة مساهمة"}
LEGAL_FORM_EN = {"LLC": "a limited liability company", "JSC": "a joint stock company"}
# The regulation of a requirement, from its code prefix (as Requirement.reference): cover and scope.
REGULATIONS_AR = {"ROSCO": "قواعد طرح الأوراق المالية والالتزامات المستمرة", "LR": "قواعد الإدراج",
                  "CG": "لائحة حوكمة الشركات"}
REGULATIONS_EN = {"ROSCO": "Rules on the Offer of Securities and Continuing Obligations", "LR": "Listing Rules",
                  "CG": "Corporate Governance Regulations"}
# How each kind of requirement is checked (Requirement.evaluated_by), for table 2.2: (code, Arabic, English).
METHODS = [
    ("CODE", "مقارنة بيانات الشركة بالحد النظامي", "Comparing the company's data with the regulatory threshold"),
    ("DOC", "التحقق من تقديم المستند المطلوب", "Checking that the required document was submitted"),
    ("MODEL", "قراءة المستندات فقرةً فقرة بنموذج ذكاء اصطناعي، مع التحقق آليًا من وجود كل اقتباس في المستند",
     ("Reading the documents article by article with an AI model, with an automatic check that every quote is in "
      "the document")),
]
ORDINALS_AR = ["الأولى", "الثانية", "الثالثة", "الرابعة", "الخامسة"]
ORDINALS_EN = ["1", "2", "3", "4", "5"]
# Element verdicts that are not a gap: left out of a finding's gap list.
NOT_A_GAP = {"covered", "not_applicable"}
# A finding with more gap articles than this may break across pages between articles (each article stays whole);
# a shorter one is kept on one page.
LONG_FINDING = 6
TOC_AR = ["1. الملخص التنفيذي", "2. نطاق التقييم والمنهجية", "3. نتائج التقييم", "4. الملاحظات التفصيلية",
          "5. خارطة الطريق", "ملحق أ: مصفوفة الامتثال", "ملحق ب: المستندات المقدمة", "إخلاء المسؤولية"]
TOC_EN = ["1. Executive summary", "2. Scope and methodology", "3. Assessment results", "4. Detailed findings",
          "5. Roadmap", "Appendix A: Compliance matrix", "Appendix B: Submitted documents", "Disclaimer"]
DISCLAIMER_AR = (
    "هذا التقرير تقييم أولي آلي مبني على المستندات المقدمة فقط، ولا يمثل موافقة أو رأيًا من هيئة السوق المالية أو السوق "
    "المالية السعودية (تداول)، ولا يغني عن العناية المهنية التي يجريها المستشار المالي والمستشار القانوني. وقد تختلف "
    "النتائج إذا تغيرت المستندات أو إجابات الشركة."
)
DISCLAIMER_EN = (
    "This report is an automated preliminary assessment based only on the documents submitted. It is not an approval "
    "or an opinion of the Capital Market Authority or the Saudi Exchange (Tadawul), and it does not replace the due "
    "diligence carried out by the financial advisor and the legal advisor. The results may differ if the documents or "
    "the company's answers change."
)
# Document type names in English (analysis-app/src/config/strings.en.ts, documentTypes).
DOCUMENT_TYPE_EN = {
    "financial_statements": "Financial statements",
    "governance_documents": "Governance documents",
    "disclosure_and_insider_policies": "Disclosure and trading policies",
    "board_information": "Board and senior executives information",
    "corporate_approvals": "Resolutions and approvals",
    "filing_documents": "Application documents",
    "articles_of_association": "Bylaws",
    "commercial_registration": "Commercial registration",
    "ownership_records": "Shareholders register",
}


def date_text(moment: datetime) -> str:
    """"26 نوفمبر 2026" / "26 November 2026", in Riyadh time, Latin digits."""
    day = moment.astimezone(RIYADH)
    return f"{day.day} {(MONTHS_EN if is_en() else MONTHS_AR)[day.month - 1]} {day.year}"


def report_number(assessment: Assessment) -> str:
    return REPORT_NUMBER.format(year=assessment.created_at.astimezone(RIYADH).year, id=assessment.id)


def market_text(assessment: Assessment) -> str:
    """The company's market; Adrej's scope is the Main Market only, so a missing answer reads as that."""
    market = getattr(assessment.company.market, "value", None) if assessment.company else None
    names = MARKET_EN if is_en() else MARKET_AR
    return names.get(market or "Main", names["Main"])


def regulation_of(checklist_id: str) -> str:
    return {"LR": "LR", "CG": "CG"}.get(checklist_id.split("-")[0], "ROSCO")


def status_html(status: str | None) -> str:
    return f'<span class="s-{STATUS_CLASS.get(status, "neutral")}">{e(status_label().get(status, status or "—"))}</span>'


def priority_html(severity: str) -> str:
    return f'<span class="p-{severity}">{severity_label(severity)}</span>'


def code(checklist_id: str) -> str:
    return f'<bdi dir="ltr">{e(checklist_id)}</bdi>'


def clamp(value: float | None) -> float:
    return max(0.0, min(100.0, value or 0.0))


def short(r: AssessmentResult) -> str:
    """A requirement's short title: the Arabic short title, or in English the first 8 words of the English
    regulation text and "…" (the rule the English interface uses, dashboard.ts shortTitleFor)."""
    if not is_en():
        return r.short_title
    words = (r.title or r.checklist_id).split()
    return " ".join(words[:8]) + ("…" if len(words) > 8 else "")


def short_with_code(r: AssessmentResult) -> str:
    """The short title for a list; in English with its code too, because two English titles cut at 8 words can be
    the same (CHK-047 and CHK-048 both start "When submitting an application for registration and offer")."""
    return f"{e(short(r))} ({code(r.checklist_id)})" if is_en() else e(short(r))


def document_type_name(code_: str) -> str:
    from app.services.document_types import name_ar

    return DOCUMENT_TYPE_EN.get(code_, code_) if is_en() else name_ar(code_)


@dataclass
class ReportData:
    """Everything the sections read, worked out once from the saved assessment (nothing hardcoded)."""
    results: list[AssessmentResult]
    gaps: list[AssessmentResult]  # severity first, then axis weight, then checklist order
    scored: list[AssessmentResult]
    groups: list  # GroupScore, in the scoring order
    critical: list[AssessmentResult]
    capped: bool


def report_data(assessment: Assessment) -> ReportData:
    results = list(assessment.results)
    position = {r.checklist_id: i for i, r in enumerate(results)}
    gaps = sorted((r for r in results if r.severity), key=lambda r: gap_sort_key(r, position))
    scored = [r for r in results if r.status in STATUS_POINTS]
    critical = [r for r in results if r.is_critical]
    return ReportData(results, gaps, scored, assessment.group_scores, critical, assessment.capped_by_critical_item)


def counted_groups(d: ReportData) -> list:
    return [g for g in d.groups if g.score is not None]


def highest_axis(d: ReportData):
    """The best axis; on a tie the heavier one (the scoring order breaks a tie of equal weights)."""
    counted = counted_groups(d)
    return min(counted, key=lambda g: (-g.score, *group_order(g.group))) if counted else None


def lowest_axis(d: ReportData):
    counted = counted_groups(d)
    return min(counted, key=lambda g: (g.score, *group_order(g.group))) if counted else None


# --- Sections ----------------------------------------------------------------------------------------------------

def cover_html(assessment: Assessment, company_name: str, now: datetime, d: ReportData) -> str:
    present = {regulation_of(r.checklist_id) for r in d.results}
    names = REGULATIONS_EN if is_en() else REGULATIONS_AR
    regulations = join(name for key, name in names.items() if key in present)
    market = market_text(assessment)
    title = t("تقرير تقييم الجاهزية<br>للطرح العام الأولي", "IPO Readiness<br>Assessment Report")
    return f"""
<div class="cover">
  <div class="cover-band">
    <div class="cover-brand">{t("أدرج", "Adrej")}</div>
    <div><div class="cover-title">{title}</div>
      <div class="cover-sub">{t("تقييم أولي قبل تعيين المستشارين", "Preliminary assessment before appointing the advisors")} — {e(market)}</div></div>
  </div>
  <dl class="cover-meta">
    <div><dt>{t("مُعد لـ", "Prepared for")}</dt><dd dir="auto">{e(company_name)}</dd></div>
    <div><dt>{t("تاريخ التقرير", "Report date")}</dt><dd>{e(date_text(now))}</dd></div>
    <div><dt>{t("رقم التقرير", "Report number")}</dt><dd><bdi dir="ltr">{e(report_number(assessment))}</bdi></dd></div>
    <div><dt>{t("الأنظمة المرجعية", "Reference regulations")}</dt><dd>{e(regulations)}</dd></div>
  </dl>
  <p class="cover-note">{t("سري — أُعد هذا التقرير لاستخدام الشركة المذكورة أعلاه فقط.",
                           "Confidential — this report was prepared for the use of the company named above only.")}</p>
</div>"""


def toc_html() -> str:
    items = "".join(f"<li>{e(x)}</li>" for x in (TOC_EN if is_en() else TOC_AR))
    return f'<section class="chapter"><h1>{t("المحتويات", "Contents")}</h1><ol class="toc">{items}</ol></section>'


def strengths(d: ReportData) -> list[str]:
    """Fixed rules: (1) the highest axis; (2) each critical requirement that is Met; (3) each requirement compared
    with a regulatory threshold by code (evaluated_by CODE: market value, public float) that is Met."""
    items = []
    best = highest_axis(d)
    if best is not None:
        items.append(f"{t('أعلى المحاور', 'Highest axis')}: {e(group_label(best.group))} ({percent(best.score)}).")
    for r in d.critical:
        if r.status == "Met":
            items.append(f"{short_with_code(r)}: {status_html(r.status)}.")
    for r in d.results:
        if r.requirement.evaluated_by == "CODE" and r.status == "Met" and not r.is_critical:
            items.append(f"{short_with_code(r)}: {status_html(r.status)}.")
    return items


def highlights(d: ReportData) -> list[str]:
    """Fixed rule: every high-priority gap, in the findings order, with its status."""
    return [f"{short_with_code(r)} ({status_html(r.status)})." for r in d.gaps if r.severity == "high"]


def general_recommendation(d: ReportData) -> str:
    """Fixed templates, chosen by: a capped level, then high gaps, then medium gaps, then none; the lowest axis added
    when there are two or more scored axes with different scores."""
    high = sum(r.severity == "high" for r in d.gaps)
    medium = sum(r.severity == "medium" for r in d.gaps)
    capping = [r for r in d.critical if r.status in CAPPING_STATUSES]
    low = level_label("Low")
    if capping:
        if is_en():
            names = join(f"“{e(short(r))}”" for r in capping)
            text = (f"Address the critical requirement {names} first, because it makes the readiness “{low}” whatever "
                    f"the score, then the other high-priority findings (total {num(high)}).")
        else:
            names = join(f"«{e(short(r))}»" for r in capping)
            text = (f"معالجة الشرط الحرج {names} أولًا، لأنه يجعل الجاهزية «{low}» مهما كانت الدرجة، "
                    f"ثم بقية الملاحظات عالية الأولوية (العدد الإجمالي {num(high)}).")
    elif high:
        text = t(f"معالجة الملاحظات عالية الأولوية ({num(high)}) قبل التعاقد مع المستشار المالي والمستشار القانوني، "
                 f"ثم الملاحظات متوسطة الأولوية ({num(medium)}).",
                 f"Address the high-priority findings ({num(high)}) before engaging the financial advisor and the "
                 f"legal advisor, then the medium-priority findings ({num(medium)}).")
    elif medium:
        text = t(f"استكمال الملاحظات متوسطة الأولوية ({num(medium)}) قبل التعاقد مع المستشار المالي والمستشار القانوني.",
                 f"Complete the medium-priority findings ({num(medium)}) before engaging the financial advisor and "
                 f"the legal advisor.")
    else:
        text = t("لا توجد ملاحظات مفتوحة؛ الخطوة التالية تعيين المستشار المالي والمستشار القانوني.",
                 "There are no open findings; the next step is to appoint the financial advisor and the legal advisor.")
    best, worst = highest_axis(d), lowest_axis(d)
    if worst is not None and len(counted_groups(d)) > 1 and worst.score != best.score:
        text += t(f" وأدنى المحاور درجةً: {e(group_label(worst.group))} ({percent(worst.score)}).",
                  f" The lowest-scoring axis: {e(group_label(worst.group))} ({percent(worst.score)}).")
    return text


def executive_html(assessment: Assessment, company_name: str, d: ReportData) -> str:
    score = assessment.display_score or 0
    level = level_label(assessment.readiness_level)
    capping = [r for r in d.critical if r.status in CAPPING_STATUSES]
    if capping:
        if is_en():
            reasons = " and ".join(f"“{e(short(r))}” is {status_html(r.status)}" for r in capping)
            cap = f"The readiness is “{level_label('Low')}” whatever the score because the critical requirement {reasons}."
        else:
            reasons = "، و".join(f"«{e(short(r))}» حالته {status_html(r.status)}" for r in capping)
            cap = f"وتُعدّ الجاهزية «{level_label('Low')}» مهما كانت الدرجة لأن الشرط الحرج {reasons}."
    elif d.critical:
        partial = [r for r in d.critical if r.status != "Met"]
        if is_en():
            cap = f"None of the critical requirements ({num(len(d.critical))}) caps the readiness level"
            if partial:
                cap += ", although " + " and ".join(f"“{e(short(r))}” is {status_html(r.status)}" for r in partial)
        else:
            cap = f"ولا يقيّد أيٌّ من الشروط الحرجة ({num(len(d.critical))}) مستوى الجاهزية"
            if partial:
                cap += "، مع أن " + "، و".join(f"«{e(short(r))}» {status_html(r.status)}" for r in partial)
        cap += "."
    else:
        cap = ""
    met = sum(r.status == "Met" for r in d.scored)
    high = sum(r.severity == "high" for r in d.gaps)
    market = market_text(assessment)
    lst = lambda items, empty: (  # noqa: E731
        '<ul class="bullets">' + "".join(f"<li>{i}</li>" for i in items) + "</ul>" if items else f"<p>{empty}</p>"
    )
    lead = t(
        f'بناءً على المستندات التي قدمتها <span dir="auto">{e(company_name)}</span>، بلغت درجة جاهزيتها للطرح العام '
        f"الأولي في {e(market)} <b>{percent(score)}</b>، وهي جاهزية <b>{e(level)}</b>. {cap}",
        f'Based on the documents submitted by <span dir="auto">{e(company_name)}</span>, its readiness score for an '
        f"initial public offering on {e(market)} is <b>{percent(score)}</b>, a <b>{e(level)}</b> readiness level. {cap}",
    )
    return f"""
<section class="chapter">
  <h1>{t("1. الملخص التنفيذي", "1. Executive summary")}</h1>
  <p class="lead">{lead}</p>
  <div class="kpis">
    <div><b>{percent(score)}</b><span>{t("درجة الجاهزية", "Readiness score")}</span></div>
    <div><b>{e(level)}</b><span>{t("مستوى الجاهزية", "Readiness level")}</span></div>
    <div><b>{num(met)} {t("من", "of")} {num(len(d.scored))}</b><span>{t("شروط مستوفاة", "Requirements met")}</span></div>
    <div><b>{num(high)}</b><span>{t("ملاحظات عالية الأولوية", "High-priority findings")}</span></div>
  </div>
  <h2>{t("أبرز نقاط القوة", "Key strengths")}</h2>{lst(strengths(d), t("لا توجد.", "None."))}
  <h2>{t("أبرز الملاحظات", "Key findings")}</h2>{lst(highlights(d), t("لا توجد ملاحظات عالية الأولوية.", "No high-priority findings."))}
  <div class="callout"><b>{t("التوصية العامة:", "General recommendation:")}</b> {general_recommendation(d)}</div>
</section>"""


def scope_html(assessment: Assessment, company_name: str, d: ReportData) -> str:
    company = assessment.company
    form_code = getattr(getattr(company, "legal_form", None), "value", None) or ""
    form = (LEGAL_FORM_EN if is_en() else LEGAL_FORM_AR).get(form_code, "")
    market = market_text(assessment)
    pages = sum(doc.page_count or 0 for doc in assessment.documents)
    methods = ""
    for key, label_ar, label_en in METHODS:
        rows = [r for r in d.results if r.requirement.evaluated_by == key]
        if not rows:
            continue
        what = (t(f"بقية الشروط ({num(len(rows))})", f"The other requirements ({num(len(rows))})") if key == "MODEL"
                else join(e(short(r)) for r in rows))
        methods += f"<tr><td>{t(label_ar, label_en)}</td><td>{what}</td></tr>"
    points = "".join(
        f'<tr><td class="status">{status_html(s)}</td><td>{num(STATUS_POINTS[s])}</td></tr>' for s in STATUS_POINTS
    )
    levels = (
        f'<tr><td>{level_label("High")}</td><td>{percent(HIGH_THRESHOLD)} {t("فأكثر", "or more")}</td></tr>'
        f'<tr><td>{level_label("Medium")}</td><td>{t("من", "From")} {percent(MEDIUM_THRESHOLD)} '
        f'{t("إلى أقل من", "to less than")} {percent(HIGH_THRESHOLD)}</td></tr>'
        f'<tr><td>{level_label("Low")}</td><td>{t("أقل من", "Less than")} {percent(MEDIUM_THRESHOLD)}</td></tr>'
    )
    labels = status_label()
    quote_open, quote_close = t("«", "“"), t("»", "”")
    capping = t(" أو ", " or ").join(f"{quote_open}{labels[s]}{quote_close}" for s in STATUS_POINTS if s in CAPPING_STATUSES)
    critical = join(f"{e(short(r))} ({code(r.checklist_id)})" for r in d.critical)
    low = level_label("Low")
    cap_note = (t(f"<p class=\"note\">الشروط الحرجة: {critical}. إذا كانت حالة أحدها {capping} تكون الجاهزية "
                  f"«{low}» مهما كانت الدرجة.</p>",
                  f"<p class=\"note\">Critical requirements: {critical}. If any of them is {capping}, the readiness "
                  f"is “{low}” whatever the score.</p>")) if d.critical else ""
    unscored = join(f"{quote_open}{labels[s]}{quote_close}" for s in labels if s not in STATUS_POINTS)
    form_text = (t("، ", ", ") + e(form)) if form else ""
    return f"""
<section class="chapter">
  <h1>{t("2. نطاق التقييم والمنهجية", "2. Scope and methodology")}</h1>
  <h2>{t("2.1 النطاق", "2.1 Scope")}</h2>
  <ul class="bullets">
    <li>{t("الشركة:", "Company:")} <span dir="auto">{e(company_name)}</span>{form_text} {t("تستهدف الإدراج في", "seeking a listing on")} {e(market)}.</li>
    <li>{t("تاريخ التحليل:", "Analysis date:")} {e(date_text(assessment.created_at))} ({t("رقم التحليل", "analysis number")} {num(str(assessment.id))}).</li>
    <li>{t(f"الشروط: {num(len(d.results))} من متطلبات ما قبل تعيين المستشارين، قُيّم منها {num(len(d.scored))} وفق إجابات الشركة.",
           f"Requirements: {num(len(d.results))} of the requirements before appointing the advisors, of which {num(len(d.scored))} were assessed according to the company's answers.")}</li>
    <li>{t(f"المستندات: {num(len(assessment.documents))} (عدد الصفحات {num(pages)})، مدرجة في الملحق ب.",
           f"Documents: {num(len(assessment.documents))} ({num(pages)} pages), listed in Appendix B.")}</li>
    <li>{t("خارج النطاق: متطلبات ما بعد تعيين المستشارين، وتُعرض في خارطة الطريق دون تقييم.",
           "Out of scope: the requirements after appointing the advisors, shown in the roadmap without assessment.")}</li>
  </ul>
  <h2>{t("2.2 طريقة التقييم", "2.2 Assessment method")}</h2>
  <table><thead><tr><th style="width:45%">{t("الطريقة", "Method")}</th><th>{t("الشروط", "Requirements")}</th></tr></thead><tbody>{methods}</tbody></table>
  <h2>{t("2.3 احتساب الدرجة", "2.3 Scoring")}</h2>
  <div class="pair">
    <table><thead><tr><th>{t("حالة الشرط", "Requirement status")}</th><th>{t("النقاط", "Points")}</th></tr></thead><tbody>{points}</tbody></table>
    <table><thead><tr><th>{t("مستوى الجاهزية", "Readiness level")}</th><th>{t("الدرجة", "Score")}</th></tr></thead><tbody>{levels}</tbody></table>
  </div>
  <p class="note">{t(f"الحالات {unscored} لا تُحتسب في الدرجة.", f"The statuses {unscored} are not counted in the score.")}</p>
  <p class="note">{t("درجة المحور = نقاط شروطه ÷ عدد شروطه المقيّمة. الدرجة الإجمالية = مجموع (درجة المحور × وزنه) ÷ مجموع أوزان المحاور المحتسبة.",
                     "Axis score = the points of its requirements ÷ the number of its assessed requirements. Overall score = the sum of (axis score × its weight) ÷ the sum of the weights of the counted axes.")}</p>
  {cap_note}
</section>"""


def results_html(assessment: Assessment, d: ReportData) -> str:
    rows = ""
    for g in d.groups:
        score = t("غير محتسب", "Not counted") if g.score is None else f"<b>{percent(g.score)}</b>"
        rows += (f"<tr><td>{e(group_label(g.group))}</td><td>{percent(g.weight)}</td>"
                 f"<td>{num(g.scoreable)}</td><td>{num(g.earned)}</td><td>{score}</td></tr>")
    counted = counted_groups(d)
    rows += (f'<tr class="total"><td>{t("الإجمالي", "Total")}</td><td>{percent(sum(g.weight for g in counted))}</td>'
             f"<td>{num(len(d.scored))}</td><td></td><td>{percent(assessment.display_score or 0)}</td></tr>")
    skipped = [g for g in d.groups if g.score is None]
    skipped_note = (f'<p class="note">{t("محاور غير محتسبة (لا شروط مقيّمة فيها):", "Axes not counted (no assessed requirements):")} '
                    f'{join(e(group_label(g.group)) for g in skipped)}.</p>') if skipped else ""
    critical = "".join(
        f'<tr><td class="code">{code(r.checklist_id)}</td><td>{e(short(r))}</td><td class="status">{status_html(r.status)}</td></tr>'
        for r in d.critical
    )
    labels = status_label()
    present = [s for s in labels if s != "Pending AI Review" or any(r.status == s for r in d.results)]
    head = "".join(f"<th>{labels[s]}</th>" for s in present)
    cells = "".join(f"<td>{num(sum(r.status == s for r in d.results))}</td>" for s in present)
    critical_table = (f'<h2>{t("3.2 الشروط الحرجة", "3.2 Critical requirements")}</h2><table><thead><tr>'
                      f'<th>{t("الرمز", "Code")}</th><th>{t("الشرط", "Requirement")}</th><th>{t("الحالة", "Status")}</th></tr>'
                      f"</thead><tbody>{critical}</tbody></table>") if d.critical else ""
    return f"""
<section class="chapter">
  <h1>{t("3. نتائج التقييم", "3. Assessment results")}</h1>
  <h2>{t("3.1 نتائج المحاور", "3.1 Results by axis")}</h2>
  <table><thead><tr><th>{t("المحور", "Axis")}</th><th>{t("الوزن", "Weight")}</th><th>{t("الشروط المقيّمة", "Assessed requirements")}</th><th>{t("النقاط", "Points")}</th><th>{t("الدرجة", "Score")}</th></tr></thead>
  <tbody>{rows}</tbody></table>{skipped_note}
  {critical_table}
  <h2>{t("3.3 توزيع الحالات", "3.3 Status distribution")}</h2>
  <table><thead><tr>{head}</tr></thead><tbody><tr>{cells}</tr></tbody></table>
  <p class="note">{t(f"إجمالي الشروط {num(len(d.results))}، منها {num(len(d.scored))} مقيّمة.",
                     f"Total requirements: {num(len(d.results))}, of which {num(len(d.scored))} assessed.")}</p>
</section>"""


def evidence_html(element) -> str:
    """The quote from the company's documents, only when the quote check found it (file and page)."""
    if not (element.quote and element.quote_verified):
        return ""
    document = f'<bdi dir="ltr">{e(element.document)}</bdi>' if element.document else ""
    page = f"{t('صفحة', 'page')} {num(element.page)}" if element.page else ""
    where = join(x for x in (document, page) if x)
    source = t("من مستندات الشركة", "From the company’s documents")
    return (f'<p class="muted">{source}{(" (" + where + ")") if where else ""}:</p>'
            f'<p class="quote" dir="auto">“{e(element.quote)}”</p>')


def article_html(element, with_note: bool = True) -> str:
    """One article: its verdict, the model's note (Arabic: note_ar, else English; English: note), and the verified
    evidence."""
    verdict = element.verdict
    note = element.note if is_en() else (element.note_ar or element.note)
    text = element.text if is_en() else (element.text_ar or element.text)
    body = ""
    if with_note:
        body = (f'<p dir="auto">{e(note)}</p>' if note
                else f'<p class="muted" dir="auto">{t("نص الفقرة:", "Article text:")} {e(text)}</p>')
    evidence = evidence_html(element)
    return (f'<li><b>{t("الفقرة", "Article")} <bdi dir="ltr">{e(element.element_id)}</bdi></b> '
            f'<span class="s-{VERDICT_CLASS.get(verdict, "neutral")}">({e(verdict_label(verdict))})</span>'
            f"{body}{evidence}</li>")


def findings_html(d: ReportData) -> str:
    title = t("4. الملاحظات التفصيلية", "4. Detailed findings")
    if not d.gaps:
        return f'<section class="chapter"><h1>{title}</h1><p>{t("لا توجد ملاحظات لهذه النتيجة.", "There are no findings for this result.")}</p></section>'
    cards = []
    align = "left" if is_en() else "right"
    for index, r in enumerate(d.gaps, 1):
        articles = [el for el in r.elements if el.verdict not in NOT_A_GAP]
        if articles:
            gap = '<ul class="articles">' + "".join(article_html(el) for el in articles) + "</ul>"
        else:  # DOC and CODE items, or no article left: the explanation written by the rule engine or the model
            explanation = (r.gap or r.status) if is_en() else (r.gap_ar or r.gap or r.status_ar)
            gap = f'<p dir="auto">{e(explanation)}</p>'
        proven = [el for el in r.elements if el.verdict == "covered" and el.quote and el.quote_verified]
        proven_row = (
            f'<div class="f-row long"><div class="k">{t("ما ثبت من المستندات", "Shown in the documents")}</div><div class="v"><ul class="articles">'
            + "".join(article_html(el, with_note=False) for el in proven) + "</ul></div></div>"
        ) if proven else ""
        # English: the evaluation's own recommendation, which names what to change; Arabic: its Arabic text.
        action = r.recommendation if is_en() else (r.recommendation_ar or r.recommendation)
        requirement = r.title if is_en() else (r.title_ar or r.title)
        long = " long" if len(articles) > LONG_FINDING else ""
        cards.append(f"""
<div class="finding{long}">
  <div class="f-head"><span class="n">{t("الملاحظة", "Finding")} {num(index)}</span><b>{e(short(r))}</b></div>
  <div class="f-row split"><div class="k">{t("المحور", "Axis")}</div><div class="v">{e(group_label(r.score_group))}</div>
    <div class="k">{t("الحالة", "Status")}</div><div class="v">{status_html(r.status)}</div></div>
  <div class="f-row split"><div class="k">{t("المرجع النظامي", "Regulatory reference")}</div><div class="v ltr" style="text-align:{align}">{code(r.checklist_id)} · {e(r.reference)}</div>
    <div class="k">{t("الأولوية", "Priority")}</div><div class="v">{priority_html(r.severity)}</div></div>
  <div class="f-row"><div class="k">{t("المتطلب", "Requirement")}</div><div class="v" dir="auto">{e(requirement)}</div></div>
  <div class="f-row long"><div class="k">{t("الفجوة", "Gap")}</div><div class="v">{gap}</div></div>
  {proven_row}
  <div class="f-row"><div class="k">{t("الإجراء الموصى به", "Recommended action")}</div><div class="v" dir="auto">{e(action) if action else "—"}</div></div>
</div>""")
    lead = t(f"عدد الملاحظات: {num(len(d.gaps))}، مرتبة حسب الأولوية ثم وزن المحور ثم ترتيب قائمة التحقق.",
             f"Number of findings: {num(len(d.gaps))}, ordered by priority, then axis weight, then checklist order.")
    return f'<section class="chapter"><h1>{title}</h1><p class="lead">{lead}</p>{"".join(cards)}</section>'


def roadmap_html(assessment: Assessment, d: ReportData) -> str:
    """Fixed rule: one phase per priority (high, then medium, then low) with its gaps in the findings order, then the
    requirements for the stage after the company hires its advisors (WITH_ADVISORS, never scored)."""
    from app.ai.arabic import item_title_ar

    ordinals = ORDINALS_EN if is_en() else ORDINALS_AR
    phases, n = [], 0
    for severity, verb_ar, verb_en in (("high", "معالجة", "Address"), ("medium", "استكمال", "Complete"),
                                       ("low", "استكمال", "Complete")):
        rows = [r for r in d.gaps if r.severity == severity]
        if not rows:
            continue
        items = "".join(f"<li>{e(short(r))} <span class=\"muted\">({code(r.checklist_id)})</span></li>" for r in rows)
        heading = t(f"المرحلة {ordinals[n]}: {verb_ar} الملاحظات {severity_label(severity)} الأولوية",
                    f"Phase {ordinals[n]}: {verb_en} the {severity_label(severity).lower()}-priority findings")
        phases.append(f'<h2>{heading}</h2><ul class="bullets">{items}</ul>')
        n += 1
    steps = assessment.next_steps
    if steps:
        rows = "".join(
            f'<tr><td class="code">{code(s.checklist_id)}</td>'
            f'<td dir="auto">{e(s.condition_text if is_en() else (item_title_ar(s.checklist_id) or s.condition_text))}</td>'
            f'<td class="ref ltr">{e(s.reference)}</td></tr>'
            for s in steps
        )
        phases.append(f'<h2>{t(f"المرحلة {ordinals[n]}: بعد تعيين المستشارين (غير مُقيَّمة)", f"Phase {ordinals[n]}: after appointing the advisors (not assessed)")}</h2>'
                      f'<p class="note" style="margin:0 0 6px">{t("متطلبات المرحلة التالية بعد تعيين المستشارين، للتخطيط فقط: لا تدخل في الدرجة ولا تُعدّ ملاحظات.", "Requirements of the next stage after appointing the advisors, for planning only: they are not in the score and are not findings.")}</p>'
                      f'<table><thead><tr><th>{t("الرمز", "Code")}</th><th>{t("المتطلب", "Requirement")}</th><th style="width:26%">{t("المرجع", "Reference")}</th></tr></thead>'
                      f"<tbody>{rows}</tbody></table>")
    empty = f'<p>{t("لا توجد خطوات.", "There are no steps.")}</p>'
    return f'<section class="chapter"><h1>{t("5. خارطة الطريق", "5. Roadmap")}</h1>{"".join(phases) or empty}</section>'


def matrix_html(d: ReportData) -> str:
    """Every requirement of the assessment, under its axis (scoring order), in the checklist order."""
    body = ""
    groups = list(GROUP_WEIGHTS) + sorted({r.score_group or "" for r in d.results} - set(GROUP_WEIGHTS))
    for group in groups:
        rows = [r for r in d.results if (r.score_group or "") == group]
        if not rows:
            continue
        body += f'<tr class="group"><td colspan="4">{e(group_label(group, t("أخرى", "Other")))}</td></tr>'
        body += "".join(
            f'<tr><td class="code">{code(r.checklist_id)}</td><td>{e(short(r))}</td>'
            f'<td class="ref ltr">{e(r.reference)}</td><td class="status">{status_html(r.status)}</td></tr>'
            for r in rows
        )
    return (f'<section class="chapter"><h1>{t("ملحق أ: مصفوفة الامتثال", "Appendix A: Compliance matrix")}</h1><table><thead><tr>'
            f'<th>{t("الرمز", "Code")}</th><th>{t("الشرط", "Requirement")}</th>'
            f'<th style="width:28%">{t("المرجع", "Reference")}</th><th>{t("الحالة", "Status")}</th></tr></thead><tbody>{body}</tbody></table></section>')


def documents_html(assessment: Assessment) -> str:
    docs = assessment.documents
    rows = "".join(
        f'<tr><td>{e(document_type_name(doc.document_type))}</td><td class="ref" dir="auto">{e(doc.original_name)}</td>'
        f"<td>{num(doc.page_count or 0)}</td></tr>"
        for doc in docs
    )
    if docs:
        rows += (f'<tr class="total"><td>{t("المجموع", "Total")}</td><td>{num(len(docs))}</td>'
                 f"<td>{num(sum(doc.page_count or 0 for doc in docs))}</td></tr>")
    table = (f'<table><thead><tr><th>{t("النوع", "Type")}</th><th>{t("الملف", "File")}</th><th>{t("الصفحات", "Pages")}</th></tr></thead><tbody>{rows}</tbody></table>'
             if docs else f'<p>{t("لا توجد مستندات مسجلة لهذا التحليل.", "No documents are recorded for this analysis.")}</p>')
    return (f'<section class="chapter"><h1>{t("ملحق ب: المستندات المقدمة", "Appendix B: Submitted documents")}</h1>{table}'
            f'<div class="disclaimer"><h1>{t("إخلاء المسؤولية", "Disclaimer")}</h1><p>{t(DISCLAIMER_AR, DISCLAIMER_EN)}</p></div></section>')


def build_report_html(assessment: Assessment, company_name: str, now: datetime | None = None,
                      language: str = "ar") -> str:
    """The whole report as one HTML document, in Arabic ("ar") or English ("en"). Reads (and so decrypts, in memory)
    the saved results."""
    token = _language.set("en" if language == "en" else "ar")
    try:
        d = report_data(assessment)
        now = now or utc_now()
        lang, direction = ("en", "ltr") if is_en() else ("ar", "rtl")
        title = t("تقرير تقييم الجاهزية للطرح العام الأولي", "IPO Readiness Assessment Report")
        return f"""<!doctype html>
<html lang="{lang}" dir="{direction}"><head><meta charset="utf-8"><title>{title}</title>
<style>{font_faces()}{css()}</style></head>
<body>
{cover_html(assessment, company_name, now, d)}
{toc_html()}
{executive_html(assessment, company_name, d)}
{scope_html(assessment, company_name, d)}
{results_html(assessment, d)}
{findings_html(d)}
{roadmap_html(assessment, d)}
{matrix_html(d)}
{documents_html(assessment)}
</body></html>"""
    finally:
        _language.reset(token)


# --- PDF ---------------------------------------------------------------------------------------------------------

def render_pdf(report_html: str) -> bytes:
    """Print the HTML with headless Chromium and return the PDF bytes. Nothing is written to disk."""
    try:
        from playwright.sync_api import Error as PlaywrightError, sync_playwright
    except ImportError:
        # The package is missing from the server's venv (pip install -r requirements.txt): a 503 with a code, not a
        # bare 500 that the client cannot read.
        raise ReportEngineError("playwright is not installed (pip install -r requirements.txt)") from None

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                context = browser.new_context(java_script_enabled=False)
                page = context.new_page()
                page.route("**/*", lambda route: route.abort())  # nothing from outside; the font is inline
                page.set_content(report_html, wait_until="load")
                return page.pdf(format="A4", print_background=True, prefer_css_page_size=True)
            finally:
                browser.close()
    except PlaywrightError as exc:
        # The message is about the browser (e.g. "Executable doesn't exist"), never about the report's content.
        raise ReportEngineError(str(exc).splitlines()[0][:200]) from None
