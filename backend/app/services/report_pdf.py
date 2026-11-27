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
"""

import base64
import html
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

from app.models import Assessment, AssessmentResult, utc_now
from app.services.scoring import CAPPING_STATUSES, GROUP_WEIGHTS, HIGH_THRESHOLD, MEDIUM_THRESHOLD, STATUS_POINTS

FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
# Saudi Arabia has no daylight saving time: UTC+3 all year (no tz database needed, which Windows lacks).
RIYADH = timezone(timedelta(hours=3))

# "Not Met" and "Insufficient Evidence" stay separate: missing evidence is not proof of non-compliance.
STATUS_LABEL = {
    "Met": "مستوفى",
    "Partially Met": "مستوفى جزئيًا",
    "Not Met": "غير مستوفى",
    "Insufficient Evidence": "لا توجد أدلة كافية",
    "Not Applicable": "لا ينطبق",
    "Pending AI Review": "بانتظار التقييم",
}
STATUS_CLASS = {
    "Met": "met",
    "Partially Met": "partial",
    "Not Met": "notmet",
    "Insufficient Evidence": "insufficient",
    "Not Applicable": "neutral",
    "Pending AI Review": "neutral",
}
GROUP_LABEL = {
    "ELIGIBILITY": "الأهلية",
    "DOCS_GOVERNANCE": "المستندات النظامية والحوكمة",
    "POST_LISTING": "الجاهزية لما بعد الإدراج",
    "SUBMISSION": "الجاهزية للتعاقد مع المستشارين",
}
SEVERITIES = ["high", "medium", "low"]
SEVERITY_LABEL = {"high": "عالية", "medium": "متوسطة", "low": "منخفضة"}
# As the report page: «الجاهزية مرتفعة».
LEVEL_LABEL = {"High": "مرتفعة", "Medium": "متوسطة", "Low": "منخفضة"}
VERDICT_LABEL = {
    "covered": "مستوفاة",
    "partly": "مستوفاة جزئيًا",
    "violated": "غير مستوفاة",
    "missing": "غير مذكورة في المستند",
    "not_shown": "لم تظهر في الصفحات المرفوعة",
    "not_applicable": "لا تنطبق",
}
VERDICT_CLASS = {
    "covered": "met",
    "partly": "partial",
    "violated": "notmet",
    "missing": "notmet",
    "not_shown": "insufficient",
    "not_applicable": "neutral",
}


class ReportEngineError(Exception):
    """Chromium could not be started (for example `playwright install chromium` was not run)."""


# --- Numbers -----------------------------------------------------------------------------------------------------

def number(value: float) -> str:
    """80.0 -> "80", 80.94 -> "80.9" (one decimal, as the score is stored)."""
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


def report_filename(company_name: str, created_at: datetime) -> str:
    """تقرير-الجاهزية-<company>-<YYYY-MM-DD>.pdf: no character Windows, macOS or Linux refuses, no path parts."""
    name = unicodedata.normalize("NFC", company_name or "")
    name = "".join(c for c in name if unicodedata.category(c)[0] != "C")  # control and format characters
    name = _INVALID_FILENAME.sub(" ", name)
    name = re.sub(r"\s+", "-", name.strip()).strip(".-")[:60].strip(".-") or "الشركة"
    day = created_at.astimezone(RIYADH).strftime("%Y-%m-%d")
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
  @bottom-left { content: "أدرج · سري"; font-family: 'IBM Plex Sans Arabic'; font-size: 8px; color: #5b6b8c;
                 direction: rtl; unicode-bidi: isolate; }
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

# Report number shown on the cover: the year of the analysis (Riyadh) and its id.
REPORT_NUMBER = "ADR-{year}-{id:04d}"
MONTHS_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر",
             "ديسمبر"]
MARKET_AR = {"Main": "السوق الرئيسية"}
LEGAL_FORM_AR = {"LLC": "شركة ذات مسؤولية محدودة", "JSC": "شركة مساهمة"}
# The regulation of a requirement, from its code prefix (as Requirement.reference): cover and scope.
REGULATIONS_AR = {"ROSCO": "قواعد طرح الأوراق المالية والالتزامات المستمرة", "LR": "قواعد الإدراج",
                  "CG": "لائحة حوكمة الشركات"}
# How each kind of requirement is checked (Requirement.evaluated_by), for table 2.2.
METHODS = [
    ("CODE", "مقارنة بيانات الشركة بالحد النظامي"),
    ("DOC", "التحقق من تقديم المستند المطلوب"),
    ("MODEL", "قراءة المستندات فقرةً فقرة بنموذج ذكاء اصطناعي، مع التحقق آليًا من وجود كل اقتباس في المستند"),
]
ORDINALS_AR = ["الأولى", "الثانية", "الثالثة", "الرابعة", "الخامسة"]
# Element verdicts that are not a gap: left out of a finding's gap list.
NOT_A_GAP = {"covered", "not_applicable"}
# A finding with more gap articles than this may break across pages between articles (each article stays whole);
# a shorter one is kept on one page.
LONG_FINDING = 6
TOC = ["1. الملخص التنفيذي", "2. نطاق التقييم والمنهجية", "3. نتائج التقييم", "4. الملاحظات التفصيلية",
       "5. خارطة الطريق", "ملحق أ: مصفوفة الامتثال", "ملحق ب: المستندات المقدمة", "إخلاء المسؤولية"]
DISCLAIMER = (
    "هذا التقرير تقييم أولي آلي مبني على المستندات المقدمة فقط، ولا يمثل موافقة أو رأيًا من هيئة السوق المالية أو السوق "
    "المالية السعودية (تداول)، ولا يغني عن العناية المهنية التي يجريها المستشار المالي والمستشار القانوني. وقد تختلف "
    "النتائج إذا تغيرت المستندات أو إجابات الشركة."
)


def date_ar(moment: datetime) -> str:
    """"26 نوفمبر 2026", in Riyadh time, Latin digits."""
    day = moment.astimezone(RIYADH)
    return f"{day.day} {MONTHS_AR[day.month - 1]} {day.year}"


def report_number(assessment: Assessment) -> str:
    return REPORT_NUMBER.format(year=assessment.created_at.astimezone(RIYADH).year, id=assessment.id)


def market_ar(assessment: Assessment) -> str:
    """The company's market; Adrej's scope is the Main Market only, so a missing answer reads as that."""
    market = getattr(assessment.company.market, "value", None) if assessment.company else None
    return MARKET_AR.get(market or "Main", MARKET_AR["Main"])


def regulation_of(checklist_id: str) -> str:
    return {"LR": "LR", "CG": "CG"}.get(checklist_id.split("-")[0], "ROSCO")


def status_html(status: str | None) -> str:
    return f'<span class="s-{STATUS_CLASS.get(status, "neutral")}">{e(STATUS_LABEL.get(status, status or "—"))}</span>'


def priority_html(severity: str) -> str:
    return f'<span class="p-{severity}">{SEVERITY_LABEL[severity]}</span>'


def code(checklist_id: str) -> str:
    return f'<bdi dir="ltr">{e(checklist_id)}</bdi>'


def clamp(value: float | None) -> float:
    return max(0.0, min(100.0, value or 0.0))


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
    regulations = "، ".join(name for key, name in REGULATIONS_AR.items() if key in present)
    market = market_ar(assessment)
    return f"""
<div class="cover">
  <div class="cover-band">
    <div class="cover-brand">أدرج</div>
    <div><div class="cover-title">تقرير تقييم الجاهزية<br>للطرح العام الأولي</div>
      <div class="cover-sub">تقييم أولي قبل تعيين المستشارين — {e(market)}</div></div>
  </div>
  <dl class="cover-meta">
    <div><dt>مُعد لـ</dt><dd dir="auto">{e(company_name)}</dd></div>
    <div><dt>تاريخ التقرير</dt><dd>{e(date_ar(now))}</dd></div>
    <div><dt>رقم التقرير</dt><dd><bdi dir="ltr">{e(report_number(assessment))}</bdi></dd></div>
    <div><dt>الأنظمة المرجعية</dt><dd>{e(regulations)}</dd></div>
  </dl>
  <p class="cover-note">سري — أُعد هذا التقرير لاستخدام الشركة المذكورة أعلاه فقط.</p>
</div>"""


def toc_html() -> str:
    items = "".join(f"<li>{e(t)}</li>" for t in TOC)
    return f'<section class="chapter"><h1>المحتويات</h1><ol class="toc">{items}</ol></section>'


def strengths(d: ReportData) -> list[str]:
    """Fixed rules: (1) the highest axis; (2) each critical requirement that is Met; (3) each requirement compared
    with a regulatory threshold by code (evaluated_by CODE: market value, public float) that is Met."""
    items = []
    best = highest_axis(d)
    if best is not None:
        items.append(f"أعلى المحاور: {e(GROUP_LABEL.get(best.group, best.group))} ({percent(best.score)}).")
    for r in d.critical:
        if r.status == "Met":
            items.append(f"{e(r.short_title)}: {status_html(r.status)}.")
    for r in d.results:
        if r.requirement.evaluated_by == "CODE" and r.status == "Met" and not r.is_critical:
            items.append(f"{e(r.short_title)}: {status_html(r.status)}.")
    return items


def highlights(d: ReportData) -> list[str]:
    """Fixed rule: every high-priority gap, in the findings order, with its status."""
    return [f"{e(r.short_title)} ({status_html(r.status)})." for r in d.gaps if r.severity == "high"]


def general_recommendation(d: ReportData) -> str:
    """Fixed templates, chosen by: a capped level, then high gaps, then medium gaps, then none; the lowest axis added
    when there are two or more scored axes with different scores."""
    high = sum(r.severity == "high" for r in d.gaps)
    medium = sum(r.severity == "medium" for r in d.gaps)
    capping = [r for r in d.critical if r.status in CAPPING_STATUSES]
    if capping:
        names = "، ".join(f"«{e(r.short_title)}»" for r in capping)
        text = (f"معالجة الشرط الحرج {names} أولًا، لأنه يجعل الجاهزية «{LEVEL_LABEL['Low']}» مهما كانت الدرجة، "
                f"ثم بقية الملاحظات عالية الأولوية (العدد الإجمالي {num(high)}).")
    elif high:
        text = (f"معالجة الملاحظات عالية الأولوية ({num(high)}) قبل التعاقد مع المستشار المالي والمستشار القانوني، "
                f"ثم الملاحظات متوسطة الأولوية ({num(medium)}).")
    elif medium:
        text = f"استكمال الملاحظات متوسطة الأولوية ({num(medium)}) قبل التعاقد مع المستشار المالي والمستشار القانوني."
    else:
        text = "لا توجد ملاحظات مفتوحة؛ الخطوة التالية تعيين المستشار المالي والمستشار القانوني."
    best, worst = highest_axis(d), lowest_axis(d)
    if worst is not None and len(counted_groups(d)) > 1 and worst.score != best.score:
        text += f" وأدنى المحاور درجةً: {e(GROUP_LABEL.get(worst.group, worst.group))} ({percent(worst.score)})."
    return text


def executive_html(assessment: Assessment, company_name: str, d: ReportData) -> str:
    score = assessment.overall_score or 0
    level = LEVEL_LABEL.get(assessment.readiness_level or "", "—")
    capping = [r for r in d.critical if r.status in CAPPING_STATUSES]
    if capping:
        reasons = "، و".join(f"«{e(r.short_title)}» حالته {status_html(r.status)}" for r in capping)
        cap = f"وتُعدّ الجاهزية «{LEVEL_LABEL['Low']}» مهما كانت الدرجة لأن الشرط الحرج {reasons}."
    elif d.critical:
        partial = [r for r in d.critical if r.status != "Met"]
        cap = f"ولا يقيّد أيٌّ من الشروط الحرجة ({num(len(d.critical))}) مستوى الجاهزية"
        if partial:
            cap += "، مع أن " + "، و".join(f"«{e(r.short_title)}» {status_html(r.status)}" for r in partial)
        cap += "."
    else:
        cap = ""
    met = sum(r.status == "Met" for r in d.scored)
    high = sum(r.severity == "high" for r in d.gaps)
    market = market_ar(assessment)
    lst = lambda items, empty: (  # noqa: E731
        '<ul class="bullets">' + "".join(f"<li>{i}</li>" for i in items) + "</ul>" if items else f"<p>{empty}</p>"
    )
    return f"""
<section class="chapter">
  <h1>1. الملخص التنفيذي</h1>
  <p class="lead">بناءً على المستندات التي قدمتها <span dir="auto">{e(company_name)}</span>، بلغت درجة جاهزيتها للطرح العام
  الأولي في {e(market)} <b>{percent(score)}</b>، وهي جاهزية <b>{e(level)}</b>. {cap}</p>
  <div class="kpis">
    <div><b>{percent(score)}</b><span>درجة الجاهزية</span></div>
    <div><b>{e(level)}</b><span>مستوى الجاهزية</span></div>
    <div><b>{num(met)} من {num(len(d.scored))}</b><span>شروط مستوفاة</span></div>
    <div><b>{num(high)}</b><span>ملاحظات عالية الأولوية</span></div>
  </div>
  <h2>أبرز نقاط القوة</h2>{lst(strengths(d), "لا توجد.")}
  <h2>أبرز الملاحظات</h2>{lst(highlights(d), "لا توجد ملاحظات عالية الأولوية.")}
  <div class="callout"><b>التوصية العامة:</b> {general_recommendation(d)}</div>
</section>"""


def scope_html(assessment: Assessment, company_name: str, d: ReportData) -> str:
    company = assessment.company
    form = LEGAL_FORM_AR.get(getattr(getattr(company, "legal_form", None), "value", None) or "", "")
    market = market_ar(assessment)
    pages = sum(doc.page_count or 0 for doc in assessment.documents)
    methods = ""
    for key, label in METHODS:
        rows = [r for r in d.results if r.requirement.evaluated_by == key]
        if not rows:
            continue
        what = (f"بقية الشروط ({num(len(rows))})" if key == "MODEL"
                else "، ".join(e(r.short_title) for r in rows))
        methods += f"<tr><td>{label}</td><td>{what}</td></tr>"
    points = "".join(
        f'<tr><td class="status">{status_html(s)}</td><td>{num(STATUS_POINTS[s])}</td></tr>' for s in STATUS_POINTS
    )
    levels = (
        f'<tr><td>{LEVEL_LABEL["High"]}</td><td>{percent(HIGH_THRESHOLD)} فأكثر</td></tr>'
        f'<tr><td>{LEVEL_LABEL["Medium"]}</td><td>من {percent(MEDIUM_THRESHOLD)} إلى أقل من {percent(HIGH_THRESHOLD)}</td></tr>'
        f'<tr><td>{LEVEL_LABEL["Low"]}</td><td>أقل من {percent(MEDIUM_THRESHOLD)}</td></tr>'
    )
    capping = " أو ".join(f"«{STATUS_LABEL[s]}»" for s in STATUS_POINTS if s in CAPPING_STATUSES)
    critical = "، ".join(f"{e(r.short_title)} ({code(r.checklist_id)})" for r in d.critical)
    cap_note = (f"<p class=\"note\">الشروط الحرجة: {critical}. إذا كانت حالة أحدها {capping} تكون الجاهزية "
                f"«{LEVEL_LABEL['Low']}» مهما كانت الدرجة.</p>") if d.critical else ""
    unscored = "، ".join(f"«{STATUS_LABEL[s]}»" for s in STATUS_LABEL if s not in STATUS_POINTS)
    return f"""
<section class="chapter">
  <h1>2. نطاق التقييم والمنهجية</h1>
  <h2>2.1 النطاق</h2>
  <ul class="bullets">
    <li>الشركة: <span dir="auto">{e(company_name)}</span>{"، " + e(form) if form else ""} تستهدف الإدراج في {e(market)}.</li>
    <li>تاريخ التحليل: {e(date_ar(assessment.created_at))} (رقم التحليل {num(str(assessment.id))}).</li>
    <li>الشروط: {num(len(d.results))} من متطلبات ما قبل تعيين المستشارين، قُيّم منها {num(len(d.scored))} وفق
        إجابات الشركة.</li>
    <li>المستندات: {num(len(assessment.documents))} (عدد الصفحات {num(pages)})، مدرجة في الملحق ب.</li>
    <li>خارج النطاق: متطلبات ما بعد تعيين المستشارين، وتُعرض في خارطة الطريق دون تقييم.</li>
  </ul>
  <h2>2.2 طريقة التقييم</h2>
  <table><thead><tr><th style="width:45%">الطريقة</th><th>الشروط</th></tr></thead><tbody>{methods}</tbody></table>
  <h2>2.3 احتساب الدرجة</h2>
  <div class="pair">
    <table><thead><tr><th>حالة الشرط</th><th>النقاط</th></tr></thead><tbody>{points}</tbody></table>
    <table><thead><tr><th>مستوى الجاهزية</th><th>الدرجة</th></tr></thead><tbody>{levels}</tbody></table>
  </div>
  <p class="note">الحالات {unscored} لا تُحتسب في الدرجة.</p>
  <p class="note">درجة المحور = نقاط شروطه ÷ عدد شروطه المقيّمة. الدرجة الإجمالية = مجموع (درجة المحور × وزنه) ÷
  مجموع أوزان المحاور المحتسبة.</p>
  {cap_note}
</section>"""


def results_html(assessment: Assessment, d: ReportData) -> str:
    rows = ""
    for g in d.groups:
        score = "غير محتسب" if g.score is None else f"<b>{percent(g.score)}</b>"
        rows += (f"<tr><td>{e(GROUP_LABEL.get(g.group, g.group))}</td><td>{percent(g.weight)}</td>"
                 f"<td>{num(g.scoreable)}</td><td>{num(g.earned)}</td><td>{score}</td></tr>")
    counted = counted_groups(d)
    rows += (f'<tr class="total"><td>الإجمالي</td><td>{percent(sum(g.weight for g in counted))}</td>'
             f"<td>{num(len(d.scored))}</td><td></td><td>{percent(assessment.overall_score or 0)}</td></tr>")
    skipped = [g for g in d.groups if g.score is None]
    skipped_note = (f'<p class="note">محاور غير محتسبة (لا شروط مقيّمة فيها): '
                    f'{"، ".join(e(GROUP_LABEL.get(g.group, g.group)) for g in skipped)}.</p>') if skipped else ""
    critical = "".join(
        f'<tr><td class="code">{code(r.checklist_id)}</td><td>{e(r.short_title)}</td><td class="status">{status_html(r.status)}</td></tr>'
        for r in d.critical
    )
    order = list(STATUS_LABEL)
    present = [s for s in order if s != "Pending AI Review" or any(r.status == s for r in d.results)]
    head = "".join(f"<th>{STATUS_LABEL[s]}</th>" for s in present)
    cells = "".join(f"<td>{num(sum(r.status == s for r in d.results))}</td>" for s in present)
    critical_table = (f"<h2>3.2 الشروط الحرجة</h2><table><thead><tr><th>الرمز</th><th>الشرط</th><th>الحالة</th></tr>"
                      f"</thead><tbody>{critical}</tbody></table>") if d.critical else ""
    return f"""
<section class="chapter">
  <h1>3. نتائج التقييم</h1>
  <h2>3.1 نتائج المحاور</h2>
  <table><thead><tr><th>المحور</th><th>الوزن</th><th>الشروط المقيّمة</th><th>النقاط</th><th>الدرجة</th></tr></thead>
  <tbody>{rows}</tbody></table>{skipped_note}
  {critical_table}
  <h2>3.3 توزيع الحالات</h2>
  <table><thead><tr>{head}</tr></thead><tbody><tr>{cells}</tr></tbody></table>
  <p class="note">إجمالي الشروط {num(len(d.results))}، منها {num(len(d.scored))} مقيّمة.</p>
</section>"""


def evidence_html(element) -> str:
    """The quote from the company's documents, only when the quote check found it (file and page)."""
    if not (element.quote and element.quote_verified):
        return ""
    document = f'<bdi dir="ltr">{e(element.document)}</bdi>' if element.document else ""
    where = "، ".join(x for x in (document, f"صفحة {num(element.page)}" if element.page else "") if x)
    return (f'<p class="muted">من مستندات الشركة{(" (" + where + ")") if where else ""}:</p>'
            f'<p class="quote" dir="auto">“{e(element.quote)}”</p>')


def article_html(element, with_note: bool = True) -> str:
    """One article: its verdict, the model's note (note_ar, else English), and the verified evidence."""
    verdict = element.verdict
    note = element.note_ar or element.note
    body = ""
    if with_note:
        body = (f'<p dir="auto">{e(note)}</p>' if note
                else f'<p class="muted" dir="auto">نص الفقرة: {e(element.text_ar or element.text)}</p>')
    evidence = evidence_html(element)
    return (f'<li><b>الفقرة <bdi dir="ltr">{e(element.element_id)}</bdi></b> '
            f'<span class="s-{VERDICT_CLASS.get(verdict, "neutral")}">({VERDICT_LABEL.get(verdict, e(verdict))})</span>'
            f"{body}{evidence}</li>")


def findings_html(d: ReportData) -> str:
    if not d.gaps:
        return '<section class="chapter"><h1>4. الملاحظات التفصيلية</h1><p>لا توجد ملاحظات لهذه النتيجة.</p></section>'
    cards = []
    for index, r in enumerate(d.gaps, 1):
        articles = [el for el in r.elements if el.verdict not in NOT_A_GAP]
        if articles:
            gap = '<ul class="articles">' + "".join(article_html(el) for el in articles) + "</ul>"
        else:  # DOC and CODE items, or no article left: the explanation written by the rule engine or the model
            gap = f'<p dir="auto">{e(r.gap_ar or r.gap or r.status_ar)}</p>'
        proven = [el for el in r.elements if el.verdict == "covered" and el.quote and el.quote_verified]
        proven_row = (
            '<div class="f-row long"><div class="k">ما ثبت من المستندات</div><div class="v"><ul class="articles">'
            + "".join(article_html(el, with_note=False) for el in proven) + "</ul></div></div>"
        ) if proven else ""
        action = r.recommendation_ar or r.recommendation
        long = " long" if len(articles) > LONG_FINDING else ""
        cards.append(f"""
<div class="finding{long}">
  <div class="f-head"><span class="n">الملاحظة {num(index)}</span><b>{e(r.short_title)}</b></div>
  <div class="f-row split"><div class="k">المحور</div><div class="v">{e(GROUP_LABEL.get(r.score_group or "", r.score_group or "—"))}</div>
    <div class="k">الحالة</div><div class="v">{status_html(r.status)}</div></div>
  <div class="f-row split"><div class="k">المرجع النظامي</div><div class="v ltr" style="text-align:right">{code(r.checklist_id)} · {e(r.reference)}</div>
    <div class="k">الأولوية</div><div class="v">{priority_html(r.severity)}</div></div>
  <div class="f-row"><div class="k">المتطلب</div><div class="v" dir="auto">{e(r.title_ar or r.title)}</div></div>
  <div class="f-row long"><div class="k">الفجوة</div><div class="v">{gap}</div></div>
  {proven_row}
  <div class="f-row"><div class="k">الإجراء الموصى به</div><div class="v" dir="auto">{e(action) if action else "—"}</div></div>
</div>""")
    return (f'<section class="chapter"><h1>4. الملاحظات التفصيلية</h1><p class="lead">عدد الملاحظات: {num(len(d.gaps))}، '
            f'مرتبة حسب الأولوية ثم وزن المحور ثم ترتيب قائمة التحقق.</p>{"".join(cards)}</section>')


def roadmap_html(assessment: Assessment, d: ReportData) -> str:
    """Fixed rule: one phase per priority (high, then medium, then low) with its gaps in the findings order, then the
    requirements for the stage after the company hires its advisors (WITH_ADVISORS, never scored)."""
    from app.ai.arabic import item_title_ar

    phases, n = [], 0
    for severity, verb in (("high", "معالجة"), ("medium", "استكمال"), ("low", "استكمال")):
        rows = [r for r in d.gaps if r.severity == severity]
        if not rows:
            continue
        items = "".join(f"<li>{e(r.short_title)} <span class=\"muted\">({code(r.checklist_id)})</span></li>" for r in rows)
        phases.append(f'<h2>المرحلة {ORDINALS_AR[n]}: {verb} الملاحظات {SEVERITY_LABEL[severity]} الأولوية</h2>'
                      f'<ul class="bullets">{items}</ul>')
        n += 1
    steps = assessment.next_steps
    if steps:
        rows = "".join(
            f'<tr><td class="code">{code(s.checklist_id)}</td><td dir="auto">{e(item_title_ar(s.checklist_id) or s.condition_text)}</td>'
            f'<td class="ref ltr">{e(s.reference)}</td></tr>'
            for s in steps
        )
        phases.append(f'<h2>المرحلة {ORDINALS_AR[n]}: بعد تعيين المستشارين (غير مُقيَّمة)</h2>'
                      '<p class="note" style="margin:0 0 6px">متطلبات المرحلة التالية بعد تعيين المستشارين، للتخطيط فقط: '
                      'لا تدخل في الدرجة ولا تُعدّ ملاحظات.</p>'
                      '<table><thead><tr><th>الرمز</th><th>المتطلب</th><th style="width:26%">المرجع</th></tr></thead>'
                      f"<tbody>{rows}</tbody></table>")
    return f'<section class="chapter"><h1>5. خارطة الطريق</h1>{"".join(phases) or "<p>لا توجد خطوات.</p>"}</section>'


def matrix_html(d: ReportData) -> str:
    """Every requirement of the assessment, under its axis (scoring order), in the checklist order."""
    body = ""
    groups = list(GROUP_WEIGHTS) + sorted({r.score_group or "" for r in d.results} - set(GROUP_WEIGHTS))
    for group in groups:
        rows = [r for r in d.results if (r.score_group or "") == group]
        if not rows:
            continue
        body += f'<tr class="group"><td colspan="4">{e(GROUP_LABEL.get(group, group or "أخرى"))}</td></tr>'
        body += "".join(
            f'<tr><td class="code">{code(r.checklist_id)}</td><td>{e(r.short_title)}</td>'
            f'<td class="ref ltr">{e(r.reference)}</td><td class="status">{status_html(r.status)}</td></tr>'
            for r in rows
        )
    return ('<section class="chapter"><h1>ملحق أ: مصفوفة الامتثال</h1><table><thead><tr><th>الرمز</th><th>الشرط</th>'
            f'<th style="width:28%">المرجع</th><th>الحالة</th></tr></thead><tbody>{body}</tbody></table></section>')


def documents_html(assessment: Assessment) -> str:
    from app.services.document_types import name_ar

    docs = assessment.documents
    rows = "".join(
        f'<tr><td>{e(name_ar(doc.document_type))}</td><td class="ref" dir="auto">{e(doc.original_name)}</td>'
        f"<td>{num(doc.page_count or 0)}</td></tr>"
        for doc in docs
    )
    if docs:
        rows += (f'<tr class="total"><td>المجموع</td><td>{num(len(docs))}</td>'
                 f"<td>{num(sum(doc.page_count or 0 for doc in docs))}</td></tr>")
    table = (f'<table><thead><tr><th>النوع</th><th>الملف</th><th>الصفحات</th></tr></thead><tbody>{rows}</tbody></table>'
             if docs else "<p>لا توجد مستندات مسجلة لهذا التحليل.</p>")
    return (f'<section class="chapter"><h1>ملحق ب: المستندات المقدمة</h1>{table}'
            f'<div class="disclaimer"><h1>إخلاء المسؤولية</h1><p>{DISCLAIMER}</p></div></section>')


def build_report_html(assessment: Assessment, company_name: str, now: datetime | None = None) -> str:
    """The whole report as one HTML document. Reads (and so decrypts, in memory) the saved results."""
    d = report_data(assessment)
    now = now or utc_now()
    return f"""<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>تقرير تقييم الجاهزية للطرح العام الأولي</title>
<style>{font_faces()}{CSS}</style></head>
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
