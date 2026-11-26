"""The readiness report as a PDF file, generated on the server with Playwright (headless Chromium).

The HTML is built here from the saved assessment (the same data GET /assessments/{id} returns) and printed by
Chromium, so the Arabic text is real, selectable text with the IBM Plex Sans Arabic font embedded (inline data URI,
from app/assets/fonts). The PDF is made in memory and returned; it is never written to disk, and no document text is
logged. The page runs with JavaScript disabled and every network request blocked: nothing is loaded from outside.

dashboard() computes the numbers the report shows (status counts, axes x statuses, gaps by severity, the score
formula, the first gaps to handle) from the results and the group scores that produced the score, as the frontend
does (analysis-app/src/pages/results/dashboard.ts). Nothing is hardcoded.
"""

import base64
import html
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

from app.models import Assessment, AssessmentResult, utc_now
from app.services.scoring import GROUP_WEIGHTS

FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
# Saudi Arabia has no daylight saving time: UTC+3 all year (no tz database needed, which Windows lacks).
RIYADH = timezone(timedelta(hours=3))

# The four statuses of a scored requirement, in the order the charts show them. "Not Met" and "Insufficient
# Evidence" stay separate: missing evidence is not proof of non-compliance.
STATUSES = ["Met", "Partially Met", "Not Met", "Insufficient Evidence"]
STATUS_LABEL = {
    "Met": "مستوفى",
    "Partially Met": "مستوفى جزئيًا",
    "Not Met": "غير مستوفى",
    "Insufficient Evidence": "معلومات غير كافية",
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
LEVEL_LABEL = {"High": "مرتفع", "Medium": "متوسط", "Low": "منخفض"}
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
TOP_GAPS = 3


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


@dataclass
class BreakdownRow:
    group: str
    score: float
    weight: int
    contribution: float  # score x weight / sum of the weights of the scored groups


@dataclass
class Dashboard:
    total: int
    status_counts: dict[str, int]
    other_counts: dict[str, int]  # Not Applicable, Pending AI Review: not scored, listed so the total adds up
    heatmap: dict[str, dict[str, int]]
    severity_counts: dict[str, int]
    breakdown: list[BreakdownRow]
    weighted_sum: float
    total_weight: int
    computed_score: float | None
    top_gaps: list[AssessmentResult] = field(default_factory=list)


def group_order(group: str | None) -> tuple[int, int]:
    """Heavier axes first; equal weights keep the scoring order."""
    groups = list(GROUP_WEIGHTS)
    return (-GROUP_WEIGHTS.get(group or "", 0), groups.index(group) if group in groups else len(groups))


def gap_sort_key(result: AssessmentResult, position: dict[str, int]) -> tuple:
    """Severity first, then the axis weight, then the checklist order."""
    return (SEVERITIES.index(result.severity), *group_order(result.score_group), position[result.checklist_id])


def dashboard(assessment: Assessment) -> Dashboard:
    results = list(assessment.results)
    position = {r.checklist_id: i for i, r in enumerate(results)}
    status_counts = {s: sum(r.status == s for r in results) for s in STATUSES}
    other_counts = {}
    for r in results:
        if r.status not in STATUSES:
            other_counts[r.status or "Pending AI Review"] = other_counts.get(r.status or "Pending AI Review", 0) + 1
    heatmap = {
        group: {s: sum(r.status == s and r.score_group == group for r in results) for s in STATUSES}
        for group in sorted(GROUP_WEIGHTS, key=group_order)
    }
    gaps = sorted((r for r in results if r.severity), key=lambda r: gap_sort_key(r, position))
    severity_counts = {s: sum(r.severity == s for r in gaps) for s in SEVERITIES}

    counted = [g for g in assessment.group_scores if g.score is not None]
    total_weight = sum(g.weight for g in counted)
    weighted_sum = sum(g.score * g.weight for g in counted)
    breakdown = [
        BreakdownRow(g.group, g.score, g.weight, g.score * g.weight / total_weight)
        for g in sorted(counted, key=lambda g: group_order(g.group))
    ]
    # The same formula and rounding as app.services.scoring.calculate_score.
    computed = round(weighted_sum / total_weight, 1) if total_weight else None
    return Dashboard(len(results), status_counts, other_counts, heatmap, severity_counts, breakdown,
                     weighted_sum, total_weight, computed, gaps[:TOP_GAPS])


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
@page { size: A4; margin: 14mm 14mm 16mm; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; font-family: 'IBM Plex Sans Arabic', sans-serif; font-size: 15px; line-height: 1.8;
       color: #1e293b; direction: rtl; text-align: right; overflow-wrap: anywhere; }
/* Three sizes only: section heading 20px, row title 16px, body 15px. */
h1, h2 { font-size: 20px; font-weight: 600; color: #0f1f4b; line-height: 1.5; margin: 0; }
h3, .row-title { font-size: 16px; font-weight: 600; color: #0f1f4b; line-height: 1.6; margin: 0; }
p { margin: 0; max-width: 70ch; }
.num, table, .tabular { font-variant-numeric: tabular-nums; }
.muted { color: #5b6b8c; }
section { margin-top: 26px; }
.section-head { border-bottom: 1px solid #dfe6f5; padding-bottom: 6px; margin-bottom: 14px; break-after: avoid; }
.brand { display: flex; justify-content: space-between; align-items: baseline; border-bottom: 2px solid #1e3a8a;
         padding-bottom: 8px; }
.meta { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px 18px; margin-top: 14px; }
.meta dt { color: #5b6b8c; } .meta dd { margin: 0; font-weight: 600; overflow-wrap: anywhere; }
.overview { display: grid; grid-template-columns: 170px 1fr; gap: 24px; align-items: center; break-inside: avoid; }
.donut { text-align: center; }
.donut svg { display: block; margin: 0 auto 4px; }
.level { font-weight: 600; }
.caution { color: #b91c1c; margin-top: 6px; }
table { width: 100%; border-collapse: collapse; }
th, td { text-align: right; padding: 5px 8px; border-bottom: 1px solid #e6ebf5; vertical-align: top; }
th { color: #5b6b8c; font-weight: 400; }
tr { break-inside: avoid; }
.formula { margin-top: 8px; }
.stack { display: flex; height: 18px; border-radius: 4px; overflow: hidden; margin: 6px 0 8px; direction: rtl; }
.legend { display: flex; flex-wrap: wrap; gap: 4px 18px; }
.swatch { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-left: 6px; }
.bg-met { background: #15803d; } .bg-partial { background: #d97706; } .bg-notmet { background: #b91c1c; }
.bg-insufficient { background: #64748b; } .bg-neutral { background: #cbd5e1; }
.heat td.cell { text-align: center; }
.bars .bar-row { display: grid; grid-template-columns: 90px 1fr 40px; gap: 10px; align-items: center; }
.bar-track { background: #eef2f9; height: 10px; border-radius: 3px; overflow: hidden; direction: rtl; }
.bar-fill { height: 100%; background: #1e3a8a; }
.keep { break-inside: avoid; }
.heat th:first-child, .heat td:first-child { width: 34%; }
.bars .bar-row { max-width: 420px; }
.badge { display: inline-block; border-radius: 999px; padding: 0 10px; font-weight: 600; white-space: nowrap; }
.b-met { background: #dcfce7; color: #166534; } .b-partial { background: #fef3c7; color: #92400e; }
.b-notmet { background: #fee2e2; color: #991b1b; } .b-insufficient { background: #e2e8f0; color: #334155; }
.b-neutral { background: #f1f5f9; color: #475569; }
.b-high { background: #fee2e2; color: #991b1b; } .b-medium { background: #fef3c7; color: #92400e; }
.b-low { background: #f1f5f9; color: #475569; }
ol.top { margin: 0; padding: 0 20px 0 0; }
.axis-head { margin-top: 20px; padding-bottom: 4px; border-bottom: 1px solid #dfe6f5; break-after: avoid; }
.gap { border-bottom: 1px solid #e6ebf5; padding: 10px 0; }
.gap-head { display: flex; gap: 10px; align-items: baseline; flex-wrap: wrap; break-after: avoid; break-inside: avoid; }
.gap-num { color: #5b6b8c; min-width: 26px; }
.article { padding: 8px 0 4px 0; margin-right: 36px; break-inside: avoid; }
.article + .article { border-top: 1px dashed #e6ebf5; }
blockquote { margin: 6px 0; padding: 2px 12px 2px 0; border-right: 3px solid #cbd5e1; color: #334155; max-width: 70ch; }
.evidence { margin-top: 4px; max-width: 70ch; }
.quote { max-width: 70ch; unicode-bidi: plaintext; }
.foot { color: #5b6b8c; margin-top: 4px; }
.plain-list { margin: 0; padding: 0; list-style: none; }
.plain-list li { padding: 6px 0; border-bottom: 1px solid #e6ebf5; break-inside: avoid; }
.disclaimer { margin-top: 30px; padding-top: 10px; border-top: 1px solid #dfe6f5; color: #5b6b8c; break-inside: avoid; }
"""


def donut(score: float) -> str:
    r, c = 52, 2 * 3.14159265 * 52
    filled = max(0.0, min(100.0, score)) / 100 * c
    return (
        f'<svg width="140" height="140" viewBox="0 0 140 140" role="img" aria-label="درجة الجاهزية {number(score)}%">'
        f'<circle cx="70" cy="70" r="{r}" fill="none" stroke="#dfe6f5" stroke-width="14"/>'
        f'<circle cx="70" cy="70" r="{r}" fill="none" stroke="#1e3a8a" stroke-width="14" stroke-linecap="butt" '
        f'stroke-dasharray="{filled:.2f} {c:.2f}" transform="rotate(-90 70 70)"/>'
        f'<text x="70" y="78" text-anchor="middle" font-size="26" font-weight="600" fill="#0f1f4b" '
        f'font-family="IBM Plex Sans Arabic" style="font-variant-numeric: tabular-nums">{number(score)}%</text>'
        "</svg>"
    )


def overview_html(assessment: Assessment, d: Dashboard) -> str:
    score = assessment.overall_score or 0
    caution = ""
    if assessment.capped_by_critical_item:
        caution = '<p class="caution">مستوى الجاهزية مقيّد بـ«منخفض» لأن متطلبًا حرجًا غير مستوفى أو بلا أدلة كافية: ' + \
            "، ".join(f'<bdi dir="ltr">{e(i.checklist_id)}</bdi>' for i in assessment.critical_items) + "</p>"
    rows = "".join(
        f"<tr><td>{e(GROUP_LABEL.get(b.group, b.group))}</td><td>{percent(b.score)}</td><td>{percent(b.weight)}</td>"
        f'<td>{num(f"{b.contribution:.2f}")}</td></tr>'
        for b in d.breakdown
    )
    formula = (
        '<div class="formula tabular">'
        f"<p>مجموع (نتيجة المحور × وزنه) = {num(d.weighted_sum)}</p>"
        f"<p>مجموع أوزان المحاور المحتسبة = {num(d.total_weight)}</p>"
        f'<p>الدرجة = <bdi dir="ltr" class="num">{number(d.weighted_sum)} ÷ {d.total_weight} = '
        f"{number(d.computed_score or 0)}%</bdi></p></div>"
    )
    return f"""
<section>
  <div class="section-head"><h2>الملخص التنفيذي</h2></div>
  <div class="overview">
    <div class="donut">{donut(score)}
      <div class="level">مستوى الجاهزية: {e(LEVEL_LABEL.get(assessment.readiness_level or "", "—"))}</div>
    </div>
    <div>
      <h3>كيف حُسبت الدرجة؟</h3>
      <table><thead><tr><th>المحور</th><th>نتيجة المحور</th><th>الوزن</th><th>المساهمة في الدرجة</th></tr></thead>
      <tbody>{rows}</tbody></table>
      {formula}
      {caution}
    </div>
  </div>
</section>"""


def status_html(d: Dashboard) -> str:
    scored = sum(d.status_counts.values())
    segments = "".join(
        f'<div class="bg-{STATUS_CLASS[s]}" style="width:{d.status_counts[s] / scored * 100:.3f}%"></div>'
        for s in STATUSES if scored and d.status_counts[s]
    )
    legend = "".join(
        f'<span><span class="swatch bg-{STATUS_CLASS[s]}"></span>{STATUS_LABEL[s]} {num(d.status_counts[s])}</span>'
        for s in STATUSES
    )
    others = "، ".join(f"{STATUS_LABEL.get(s, s)} {num(n)}" for s, n in d.other_counts.items())
    total_note = f'<p class="muted">إجمالي المتطلبات {num(d.total)}' + (f" (منها غير محتسبة: {others})" if others else "") + "</p>"
    head = "".join(f"<th>{STATUS_LABEL[s]}</th>" for s in STATUSES)
    peak = max([n for row in d.heatmap.values() for n in row.values()] + [1])
    body = ""
    for group, row in d.heatmap.items():
        cells = ""
        for s in STATUSES:
            n = row[s]
            alpha = 0.08 + 0.82 * n / peak if n else 0
            color = "#ffffff" if alpha > 0.5 else "#0f1f4b"
            cells += f'<td class="cell" style="background: rgba(30,58,138,{alpha:.2f}); color: {color}">{num(n)}</td>'
        body += f"<tr><td>{e(GROUP_LABEL.get(group, group))}</td>{cells}</tr>"
    sev_peak = max(list(d.severity_counts.values()) + [1])
    bars = "".join(
        f'<div class="bar-row"><span>{SEVERITY_LABEL[s]}</span><div class="bar-track"><div class="bar-fill" '
        f'style="width:{d.severity_counts[s] / sev_peak * 100:.1f}%"></div></div>{num(d.severity_counts[s])}</div>'
        for s in SEVERITIES
    )
    return f"""
<section>
  <div class="section-head"><h2>حالة المتطلبات</h2></div>
  <div class="stack" role="img" aria-label="توزيع حالات المتطلبات">{segments}</div>
  <div class="legend">{legend}</div>
  {total_note}
  <div class="keep" style="margin-top:16px"><h3>المحاور والحالات</h3>
    <table class="heat"><thead><tr><th>المحور</th>{head}</tr></thead><tbody>{body}</tbody></table></div>
  <div class="bars keep" style="margin-top:16px"><h3>الفجوات حسب الأهمية</h3>{bars}</div>
</section>"""


def top_gaps_html(d: Dashboard) -> str:
    if not d.top_gaps:
        return ""
    items = "".join(
        f'<li><span class="row-title">{e(r.short_title)}</span> · {e(GROUP_LABEL.get(r.score_group or "", ""))} '
        f'<span class="badge b-{r.severity}">{SEVERITY_LABEL[r.severity]}</span></li>'
        for r in d.top_gaps
    )
    return f'<section><div class="section-head"><h2>ابدأ بهذه</h2></div><ol class="top">{items}</ol></section>'


def article_html(element) -> str:
    verdict = element.verdict
    note = element.note_ar or element.note
    evidence = ""
    if element.quote and element.quote_verified:
        where = "، ".join(x for x in (e(element.document), f"صفحة {num(element.page)}" if element.page else "") if x)
        # The quote on its own line with its own direction: an English quote inside the Arabic label line would be
        # reordered by the bidi algorithm (its quotation marks and first words would move).
        evidence = (
            f'<p class="evidence muted">من مستندات الشركة{(" (" + where + ")") if where else ""}:</p>'
            f'<p class="quote" dir="auto">“{e(element.quote)}”</p>'
        )
    return f"""
<div class="article">
  <p><span class="badge b-{VERDICT_CLASS.get(verdict, 'neutral')}">{VERDICT_LABEL.get(verdict, e(verdict))}</span>
     <bdi dir="ltr" class="muted">{e(element.element_id)}</bdi></p>
  {f'<p class="quote" dir="auto">{e(note)}</p>' if note else ""}
  <blockquote dir="auto">{e(element.text_ar or element.text)}</blockquote>
  {evidence}
</div>"""


def gaps_html(assessment: Assessment) -> str:
    results = list(assessment.results)
    position = {r.checklist_id: i for i, r in enumerate(results)}
    gaps = sorted((r for r in results if r.severity), key=lambda r: gap_sort_key(r, position))
    if not gaps:
        return '<section><div class="section-head"><h2>الفجوات</h2></div><p>لا توجد فجوات مسجلة لهذه النتيجة.</p></section>'
    out, index = [], 0
    for group in sorted({r.score_group for r in gaps}, key=group_order):
        out.append(f'<h3 class="axis-head">{e(GROUP_LABEL.get(group or "", group or "أخرى"))}</h3>')
        for r in (g for g in gaps if g.score_group == group):
            index += 1
            articles = "".join(article_html(el) for el in r.elements)
            if not articles:  # DOC and CODE items: the explanation written by the rule engine
                articles = f'<div class="article"><p dir="auto">{e(r.gap_ar or r.gap or r.status_ar)}</p></div>'
            out.append(f"""
<div class="gap">
  <div class="gap-head"><span class="gap-num">{num(index)}</span><span class="row-title">{e(r.short_title)}</span>
    <span class="badge b-{r.severity}">{SEVERITY_LABEL[r.severity]}</span>
    <span class="badge b-{STATUS_CLASS.get(r.status, 'neutral')}">{STATUS_LABEL.get(r.status, e(r.status))}</span></div>
  {articles}
  <p class="foot"><bdi dir="ltr">{e(r.checklist_id)}</bdi> · <span dir="auto">{e(r.reference)}</span></p>
</div>""")
    return f'<section><div class="section-head"><h2>الفجوات <span class="muted">{num(len(gaps))}</span></h2></div>{"".join(out)}</section>'


def recommendations_html(assessment: Assessment) -> str:
    results = list(assessment.results)
    position = {r.checklist_id: i for i, r in enumerate(results)}
    recs = sorted((r for r in results if r.severity and (r.recommendation_ar or r.recommendation)),
                  key=lambda r: gap_sort_key(r, position))
    if not recs:
        return ""
    items = "".join(
        f'<li><span class="row-title">{e(r.short_title)}</span> <span class="badge b-{r.severity}">{SEVERITY_LABEL[r.severity]}</span>'
        f'<p dir="auto">{e(r.recommendation_ar or r.recommendation)}</p></li>'
        for r in recs
    )
    return f'<section><div class="section-head"><h2>التوصيات</h2></div><ul class="plain-list">{items}</ul></section>'


def next_steps_html(assessment: Assessment) -> str:
    steps = assessment.next_steps
    if not steps:
        return ""
    from app.ai.arabic import item_title_ar

    items = "".join(
        f'<li><span dir="auto">{e(item_title_ar(s.checklist_id) or s.condition_text)}</span>'
        f'<p class="foot"><bdi dir="ltr">{e(s.checklist_id)}</bdi> · <span dir="auto">{e(s.reference)}</span></p></li>'
        for s in steps
    )
    return (
        '<section><div class="section-head"><h2>الخطوات التالية بعد تعيين المستشارين</h2></div>'
        "<p>تخص هذه المتطلبات المرحلة التالية بعد تعيين المستشارين، وتُعرض للتخطيط. لا تدخل في احتساب درجة الجاهزية "
        f'ولا تُعدّ فجوات.</p><ul class="plain-list">{items}</ul></section>'
    )


def documents_html(assessment: Assessment) -> str:
    if not assessment.documents:
        return ""
    items = "".join(f'<li dir="auto">{e(d.original_name)}</li>' for d in assessment.documents)
    return f'<section><div class="section-head"><h2>المستندات المرفوعة</h2></div><ul class="plain-list">{items}</ul></section>'


def build_report_html(assessment: Assessment, company_name: str, now: datetime | None = None) -> str:
    """The whole report as one HTML document. Reads (and so decrypts, in memory) the saved results."""
    d = dashboard(assessment)
    fmt = lambda t: t.astimezone(RIYADH).strftime("%Y-%m-%d")  # noqa: E731
    return f"""<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>تقرير الجاهزية للإدراج</title>
<style>{font_faces()}{CSS}</style></head>
<body>
<header class="brand"><h1>تقرير تقييم الجاهزية للإدراج</h1><span class="muted">أدرج · Adrej</span></header>
<dl class="meta">
  <div><dt>اسم الشركة</dt><dd dir="auto">{e(company_name)}</dd></div>
  <div><dt>رقم التحليل</dt><dd>{num(str(assessment.id))}</dd></div>
  <div><dt>تاريخ التحليل</dt><dd>{num(fmt(assessment.created_at))}</dd></div>
  <div><dt>تاريخ إصدار التقرير</dt><dd>{num(fmt(now or utc_now()))}</dd></div>
</dl>
{overview_html(assessment, d)}
{status_html(d)}
{top_gaps_html(d)}
{gaps_html(assessment)}
{recommendations_html(assessment)}
{next_steps_html(assessment)}
{documents_html(assessment)}
<footer class="disclaimer"><p>هذا التقرير أداة تقييم أولي مساعدة، ولا يمثل موافقة أو شهادة امتثال صادرة عن هيئة السوق
المالية. تُراجع النتائج والمراجع من قبل مختصين قبل اتخاذ أي قرار بالإدراج.</p></footer>
</body></html>"""


# --- PDF ---------------------------------------------------------------------------------------------------------

FOOTER = (
    '<div style="width:100%; font-size:9px; color:#5b6b8c; text-align:center; font-family:sans-serif;">'
    '<span class="pageNumber"></span> / <span class="totalPages"></span></div>'
)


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
                return page.pdf(
                    format="A4",
                    print_background=True,
                    prefer_css_page_size=True,
                    display_header_footer=True,
                    header_template="<span></span>",
                    footer_template=FOOTER,
                )
            finally:
                browser.close()
    except PlaywrightError as exc:
        # The message is about the browser (e.g. "Executable doesn't exist"), never about the report's content.
        raise ReportEngineError(str(exc).splitlines()[0][:200]) from None
