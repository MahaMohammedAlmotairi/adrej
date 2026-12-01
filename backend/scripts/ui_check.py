"""Browser checks of the results pages, the gaps list, the PDF download and the sidebar, on test data only.

Checks (PASS/FAIL each): the result page shows the score, level and one bar per axis as stored, without the
removed dashboard (donut, "How was the score calculated?", heatmap, gaps by severity); the report's executive summary
(gauge equal to the score, summary text with "not met" and "insufficient" counted apart); the accordion (mouse and
keyboard, aria-expanded), each gap in a card and the three filters; the recommendations page (one card each, the
same three filters alone and combined, the count, the message when nothing matches, clear filters); on both pages, choosing another analysis resets the filters; evidence with its file and page; the PDF downloads directly with a
valid file name, real text and the embedded font, without sidebar or button text, with the reference sections in
order, the screen's score, axis scores and number of findings, the report number and no placeholder text; the report
in the English interface (left to right, English heading and summary, the same score, an English PDF); the sidebar on desktop (full width
when closed, bars follow, remembered after a refresh) and on mobile (closed by default, overlay, Esc, click outside,
link); /settings redirects home; the landing page; no console errors.

Run from backend/ with the venv active, AFTER `python -m scripts.live_run` says READY (in another terminal):

    python -m scripts.ui_check

It starts its own Vite dev server on port 5180 (proxy to the live_run server) and stops it at the end; your own
servers on 8000/5173 are not touched. Needs `npm install` in analysis-app/ and `playwright install chromium`.
Screenshots and the downloaded PDF go to results/ui/ (git-ignored). Exit code 1 if any check fails.
"""

import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import time

import httpx2 as httpx
import pymupdf
from playwright.sync_api import sync_playwright

from app.database import BACKEND_DIR

OUT = BACKEND_DIR / "results" / "ui"
STATE_FILE = OUT / "live_state.json"
APP_PORT = 5180
APP = f"http://127.0.0.1:{APP_PORT}"
if not STATE_FILE.exists():
    sys.exit("No results/ui/live_state.json: start `python -m scripts.live_run` first and wait for READY.")
state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
AID = state["assessment_id"]
results: list[tuple[str, bool, str]] = []
console_errors: list[str] = []


def start_vite() -> subprocess.Popen:
    """The frontend dev server on APP_PORT, its /api proxy pointed at the live_run server."""
    try:
        httpx.get(APP, timeout=1)
        sys.exit(f"Port {APP_PORT} is already in use: stop what runs there (it is not one of your usual ports).")
    except httpx.HTTPError:
        pass
    npx = shutil.which("npx")  # npx.cmd on Windows
    if not npx:
        sys.exit("npx not found: install Node.js and run `npm install` in analysis-app/.")
    process = subprocess.Popen(
        [npx, "vite", "--port", str(APP_PORT), "--strictPort"],
        cwd=BACKEND_DIR.parent / "analysis-app",
        env={**os.environ, "API_PROXY_TARGET": f"http://127.0.0.1:{state['port']}"},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    atexit.register(process.terminate)
    deadline = time.time() + 60
    while time.time() < deadline:
        try:
            httpx.get(APP, timeout=1)
            return process
        except httpx.HTTPError:
            time.sleep(0.5)
    sys.exit("The Vite dev server did not start within 60 s.")


OUT.mkdir(parents=True, exist_ok=True)
start_vite()


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)


api = httpx.Client(base_url=f"http://127.0.0.1:{state['port']}", headers={"Authorization": f"Bearer {state['token']}"})
body = api.get(f"/assessments/{AID}").json()
api_results = body["results"]
api_gaps = [r for r in api_results if r["severity"]]
# The second analysis of live_run (market value and public float empty), for the filter reset on switching.
AID2 = state["second_assessment_id"]
api_gaps2 = [r for r in api.get(f"/assessments/{AID2}").json()["results"] if r["severity"]]
api_recs2 = [r for r in api_gaps2 if r.get("recommendation") or r.get("recommendation_ar")]


def new_page(browser, width: int, height: int, sidebar: str | None = None):
    context = browser.new_context(viewport={"width": width, "height": height}, accept_downloads=True, locale="ar-SA")
    init = f"localStorage.setItem('adrej.token', {json.dumps(state['token'])});"
    if sidebar is not None:
        init += f"if (!sessionStorage.getItem('seeded')) {{ localStorage.setItem('adrej.sidebarOpen', '{sidebar}'); sessionStorage.setItem('seeded', '1'); }}"
    context.add_init_script(init)
    page = context.new_page()
    page.on("console", lambda m: console_errors.append(f"{m.type}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda e: console_errors.append(f"pageerror: {e}"))
    return context, page


def nums(text: str) -> list[float]:
    return [float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)]


with sync_playwright() as p:
    browser = p.chromium.launch()

    # ---------------------------------------------------------------- result page (score, level, axes)
    context, page = new_page(browser, 1366, 900, sidebar="true")
    page.goto(f"{APP}/result?id={AID}")
    page.wait_for_selector("[role=progressbar]")
    page.wait_for_timeout(500)
    stored = body["overall_score"]
    shown = nums(page.locator("p.text-5xl").inner_text())[0]
    # The backend sends a whole number; the page shows it as received (no rounding in the frontend).
    check("result: score shown equals the stored score (a whole number, as sent)",
          stored == int(stored) and shown == stored, f"{shown} vs {stored}")
    level_ar = {"High": "مرتفع", "Medium": "متوسط", "Low": "منخفض"}[body["readiness_level"]]
    level_text = page.locator("text=مستوى الجاهزية").first.inner_text()
    check("result: level badge matches the stored level", level_ar in level_text, level_text.replace("\n", " "))
    bars = page.locator("[role=progressbar]")
    groups = body["groups"]
    values = [bars.nth(i).get_attribute("aria-valuenow") for i in range(bars.count())]
    expected = [None if g["score"] is None else f"{g['score']:g}" for g in groups]
    check("result: one bar per axis with the stored axis score", values == expected, f"{values} vs {expected}")
    removed = ("كيف حُسبت الدرجة؟", "المحاور والحالات", "الفجوات حسب الأهمية", "ابدأ بهذه", "حالة المتطلبات")
    check("result: removed dashboard is not shown", all(page.locator(f"text={w}").count() == 0 for w in removed))
    page.screenshot(path=str(OUT / "ui_result.png"), full_page=True)

    # Sidebar on desktop: close -> full width, the axis bars follow; remembered after reload.
    bar_open = bars.first.bounding_box()["width"]
    toggle = page.get_by_role("button", name="إظهار/إخفاء القائمة")
    check("hamburger has aria-expanded true when open", toggle.get_attribute("aria-expanded") == "true")
    toggle.click()
    page.wait_for_timeout(450)
    main_margin = page.evaluate("getComputedStyle(document.querySelector('main')).marginInlineStart")
    bar_closed = bars.first.bounding_box()["width"]
    sidebar_box = page.locator("#app-sidebar").bounding_box()
    check("closed: sidebar hidden, content full width, bars wider",
          toggle.get_attribute("aria-expanded") == "false" and main_margin == "0px" and bar_closed > bar_open
          and (sidebar_box["x"] >= 1366 or sidebar_box["x"] + sidebar_box["width"] <= 0),
          f"margin {main_margin}, bar {bar_open:.0f} -> {bar_closed:.0f}px, sidebar x {sidebar_box['x']:.0f}")
    check("closed sidebar is inert (links not focusable)", page.locator("#app-sidebar").get_attribute("inert") is not None)
    page.reload()
    page.wait_for_selector("[role=progressbar]")
    check("closed state remembered after refresh",
          page.get_by_role("button", name="إظهار/إخفاء القائمة").get_attribute("aria-expanded") == "false")
    page.get_by_role("button", name="إظهار/إخفاء القائمة").click()
    page.wait_for_timeout(400)
    page.reload()
    page.wait_for_selector("[role=progressbar]")
    check("open state remembered after refresh",
          page.get_by_role("button", name="إظهار/إخفاء القائمة").get_attribute("aria-expanded") == "true")
    check("no Settings link in the sidebar", page.locator("#app-sidebar >> text=الإعدادات").count() == 0)

    # ---------------------------------------------------------------- gaps list
    page.goto(f"{APP}/gaps?id={AID}")
    page.wait_for_selector("[aria-controls] >> nth=1")
    # Each gap is a card (components/Card, as on the recommendations page): li > Card div > h3 > button.
    rows = page.locator("li h3 > button[aria-expanded]")
    check("one row per gap", rows.count() == len(api_gaps), f"{rows.count()} rows, {len(api_gaps)} gaps")
    check("every gap in a card (rounded-xl border bg-surface, as the recommendations)",
          page.locator("li > div.rounded-xl.border.bg-surface h3 > button[aria-expanded]").count() == len(api_gaps))
    first = rows.nth(0)
    check("rows collapsed at first", first.get_attribute("aria-expanded") == "false")
    first.click()
    panel = page.locator(f"#{first.get_attribute('aria-controls').replace(':', chr(92) + ':')}")
    check("click expands the row and shows its details", first.get_attribute("aria-expanded") == "true" and panel.is_visible())
    details = panel.inner_text()
    check("details: requirement ID · reference footer", "·" in details and re.search(r"[A-Z]{2,3}-\d+", details) is not None)
    check("details: blockquote with the regulation text", panel.locator("blockquote").count() >= 1)
    second = rows.nth(1)
    second.focus()
    page.keyboard.press("Enter")
    expanded_enter = second.get_attribute("aria-expanded") == "true"
    page.keyboard.press("Space")
    check("keyboard: Enter opens and Space closes a row",
          expanded_enter and second.get_attribute("aria-expanded") == "false")
    evidence_rows = 0
    for i in range(rows.count()):
        if rows.nth(i).get_attribute("aria-expanded") == "false":
            rows.nth(i).click()
    evidence_rows = page.locator("text=من مستندات الشركة").count()
    has_quotes = sum(1 for r in api_gaps for e in r["elements"] if e["quote_verified"] and e["quote"])
    check("evidence with its location shown for every verified quote", evidence_rows == has_quotes,
          f"{evidence_rows} shown, {has_quotes} verified quotes in the gaps")
    check("parenthetical status text replaced by badges", page.locator("text=(غير مذكورة في المستند)").count() == 0)
    page.screenshot(path=str(OUT / "ui_gaps.png"), full_page=True)

    severity_select = page.get_by_label("الأهمية")
    severity_select.select_option("high")
    high = sum(r["severity"] == "high" for r in api_gaps)
    check("severity filter", rows.count() == high, f"{rows.count()} rows for high, data {high}")
    severity_select.select_option("")
    status_select = page.get_by_label("الحالة")
    offered = [o for o in status_select.locator("option").evaluate_all("els => els.map(e => e.value)") if o]
    to_api = {"met": "Met", "partially_met": "Partially Met", "not_met": "Not Met", "insufficient": "Insufficient Evidence"}
    present = sorted({k for k, v in to_api.items() if any(r["status"] == v for r in api_gaps)})
    check("status filter offers exactly the statuses present in the gaps", sorted(offered) == present, f"{offered}")
    for value in offered:
        status_select.select_option(value)
        expected = sum(r["status"] == to_api[value] for r in api_gaps)
        check(f"status filter ({value})", rows.count() == expected, f"{rows.count()} vs {expected}")
    status_select.select_option("")
    axis_select = page.get_by_label("المحور")
    axis_select.select_option("ELIGIBILITY")
    elig = sum(r["score_group"] == "ELIGIBILITY" for r in api_gaps)
    check("axis filter", rows.count() == elig, f"{rows.count()} vs {elig}")
    axis_select.select_option("")

    # ---------------------------------------------------------------- recommendations filters
    # Expected values from the API, never from app code: a recommendation is a gap with a recommendation text, and
    # its importance, axis and status are those of that result.
    api_recs = [r for r in api_gaps if r.get("recommendation") or r.get("recommendation_ar")]
    page.goto(f"{APP}/recommendations?id={AID}")
    page.wait_for_selector("main ol > li")
    cards = page.locator("main ol > li")
    rec_count = page.locator("main fieldset p[aria-live]")
    check("recommendations: one card per recommendation", cards.count() == len(api_recs),
          f"{cards.count()} vs {len(api_recs)}")
    check("recommendations: count label", rec_count.inner_text().strip() == f"{len(api_recs)} توصية",
          rec_count.inner_text())
    selects = {name: page.get_by_label(name) for name in ("الأهمية", "المحور", "الحالة")}
    check("recommendations: the three filters default to الكل",
          all(sel.input_value() == "" and sel.locator("option").first.inner_text() == "الكل" for sel in selects.values()))

    def recs_matching(severity="", group="", status=""):
        return [r for r in api_recs if (not severity or r["severity"] == severity)
                and (not group or r["score_group"] == group) and (not status or r["status"] == to_api[status])]

    def set_filters(severity="", group="", status=""):
        selects["الأهمية"].select_option(severity)
        selects["المحور"].select_option(group)
        selects["الحالة"].select_option(status)

    combos = [("high", "", ""), ("medium", "", ""), ("", "DOCS_GOVERNANCE", ""), ("", "ELIGIBILITY", ""),
              ("", "", "not_met"), ("", "", "partially_met"), ("high", "DOCS_GOVERNANCE", ""),
              ("high", "ELIGIBILITY", "partially_met"), ("medium", "", "partially_met")]
    for combo in combos:
        set_filters(*combo)
        expected = len(recs_matching(*combo))
        label = rec_count.inner_text().strip()
        check(f"recommendations filter {combo}", cards.count() == expected
              and label == (f"{expected} توصية" if expected == len(api_recs) else f"{expected} من {len(api_recs)} توصية"),
              f"{cards.count()} cards, label {label!r}, expected {expected}")
    # A combination that matches nothing: the empty-state message, not a blank page.
    empty = next(((sv, g, st) for sv in ("high", "medium") for g in {r["score_group"] for r in api_recs}
                  for st in ("not_met", "partially_met") if not recs_matching(sv, g, st)), None)
    if empty:
        set_filters(*empty)
        check("recommendations: no match shows the message", cards.count() == 0
              and page.locator("text=لا توجد توصيات تطابق التصفية.").is_visible(), f"{empty}")
    page.screenshot(path=str(OUT / "ui_recommendations_filtered.png"), full_page=True)
    page.get_by_role("button", name="إلغاء التصفية").click()
    check("recommendations: clear filters shows all again", cards.count() == len(api_recs)
          and all(sel.input_value() == "" for sel in selects.values()))
    page.screenshot(path=str(OUT / "ui_recommendations.png"), full_page=True)

    # ---------------------------------------------------------------- filters reset on another analysis
    def reset_on_switch(view: str, items: list, noun: str, item_locator: str, first_total: int) -> None:
        page.goto(f"{APP}/{view}?id={AID}")
        page.wait_for_selector(item_locator)
        count = page.locator("main fieldset p[aria-live]")
        for name in ("الأهمية", "المحور", "الحالة"):
            select = page.get_by_label(name)
            values = [v for v in select.locator("option").evaluate_all("els => els.map(e => e.value)") if v]
            select.select_option(values[0])
        set_ok = count.inner_text().strip() != f"{first_total} {noun}"
        page.get_by_label("التحليل", exact=True).select_option(str(AID2))
        page.wait_for_url(re.compile(rf"id={AID2}\b"))
        expected = f"{len(items)} {noun}"
        page.wait_for_function(
            "t => document.querySelector('main fieldset p[aria-live]')?.textContent.trim() === t", arg=expected)
        check(f"{view}: switching analysis resets every filter to الكل with the full count",
              set_ok and all(page.get_by_label(n).input_value() == "" for n in ("الأهمية", "المحور", "الحالة"))
              and page.locator(item_locator).count() == len(items),
              f"filters set first {set_ok}; label {count.inner_text().strip()!r}, expected {expected!r}; "
              f"{page.locator(item_locator).count()} items vs {len(items)}")

    check("second analysis differs from the first (so the reset is visible)",
          (len(api_gaps2), len(api_recs2)) != (len(api_gaps), len(api_recs)),
          f"gaps {len(api_gaps)} -> {len(api_gaps2)}, recommendations {len(api_recs)} -> {len(api_recs2)}")
    reset_on_switch("gaps", api_gaps2, "فجوة", "li h3 > button[aria-expanded]", len(api_gaps))
    reset_on_switch("recommendations", api_recs2, "توصية", "main ol > li", len(api_recs))

    # ---------------------------------------------------------------- report download
    page.goto(f"{APP}/report?id={AID}")
    page.wait_for_selector("text=تنزيل التقرير (PDF)")
    check("no print button", page.locator("text=طباعة").count() == 0)
    gauge = nums(page.locator(".report-gauge-inner b").inner_text())[0]
    check("report: executive summary gauge equals the stored score", gauge == stored, f"{gauge} vs {stored}")
    summary = page.locator(".report-summary-card p").first.inner_text()
    n_not_met = sum(r["status"] == "Not Met" for r in api_results)
    n_no_evidence = sum(r["status"] == "Insufficient Evidence" for r in api_results)
    check("report: summary counts not met and insufficient apart, matching the data",
          f"وغير المستوفاة: {n_not_met}، والتي لا توجد لها أدلة كافية: {n_no_evidence}." in summary
          and "أو التي لا توجد" not in summary, summary[:160])
    page.screenshot(path=str(OUT / "ui_report_full.png"), full_page=True)
    with page.expect_download(timeout=60000) as info:
        page.get_by_role("button", name="تنزيل التقرير (PDF)").click()
    download = info.value
    target = OUT / "downloaded_report.pdf"
    download.save_as(str(target))
    name = download.suggested_filename
    check("PDF downloads directly with the company name and date",
          name.startswith("تقرير-الجاهزية-شركة-رمال") and name.endswith(".pdf") and not set('\\/:*?"<>|') & set(name),
          name)
    data = target.read_bytes()
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        page_texts = [pg.get_text() for pg in pdf]
        text = "".join(page_texts)
        fonts = {f[3] for pg in pdf for f in pg.get_fonts()}
        pages = pdf.page_count
        for i in range(pages):
            pdf[i].get_pixmap(dpi=70).save(str(OUT / f"live_pdf_p{i + 1}.png"))
    check("PDF is real text with the font embedded", data.startswith(b"%PDF-") and len(text) > 2000
          and any("IBMPlexSansArabic" in f for f in fonts), f"{pages} pages, {len(text)} chars, fonts {sorted(fonts)}")
    check("PDF has no sidebar, button or filter text",
          all(w not in text for w in ("إظهار/إخفاء القائمة", "تنزيل التقرير", "إلغاء التصفية", "تصفية الفجوات", "الإعدادات", "طباعة")))
    # The PDF follows the design reference: its sections in order, the screen's numbers, real data only.
    # (Only words PyMuPDF extracts without the Arabic ligature problem are searched; see the README.)
    screen_axes = [t.strip() for t in page.locator(".report-bar-value").all_inner_texts()]
    screen_gaps = int(nums(page.locator(".report-kpis > div").nth(1).inner_text())[0])
    flat = re.sub(r"\s+", "", text)
    headings = ("الملخص التنفيذي", "نطاق التقييم", "نتائج التقييم", "خارطة الطريق", "مصفوفة", "المستندات المقدمة")
    # Each heading on or after the page of the previous one, after the cover and the contents (page 2 lists them
    # all; a heading's words can also appear in an earlier section's text, e.g. "خارطة الطريق" in 2.1).
    found, start = [], 2
    for h in headings:
        hit = next((i for i in range(start, len(page_texts)) if h in page_texts[i]), None)
        found.append(None if hit is None else hit + 1)
        start = hit if hit is not None else len(page_texts)
    check("PDF has the reference sections in order, after the cover and contents",
          None not in found and found == sorted(found) and "المحتويات" in page_texts[1], f"first pages {found}")
    check("PDF numbers match the screen (score, axis scores, number of findings)",
          f"{gauge:g}%" in flat and all(v.replace(" ", "") in flat for v in screen_axes)
          and text.count("المرجع النظامي") == screen_gaps,
          f"score {gauge}, axes {screen_axes}, findings {text.count('المرجع النظامي')} vs screen {screen_gaps}")
    created = body["created_at"][:4]
    check("PDF cover has the report number and no placeholder text",
          f"ADR-{created}-{int(AID):04d}" in text and all(w not in text for w in ("[هنا", "هنا تظهر", "placeholder")))
    page.screenshot(path=str(OUT / "ui_report.png"))

    # ---------------------------------------------------------------- the report in English (2026-12-01)
    # Criteria written before the first run: in the English interface the report reads left to right in English
    # (heading, summary from summary_en, no Arabic in its fixed texts), shows the same score as the Arabic one, and
    # its PDF downloads in English (file name Readiness-Report-..., English headings, the same score).
    en_context, en_page = new_page(browser, 1366, 900)
    en_page.add_init_script("localStorage.setItem('adrej.language', 'en');")
    en_page.goto(f"{APP}/report?id={AID}")
    en_page.wait_for_selector("#adrej-report")
    report = en_page.locator("#adrej-report")
    en_text = report.inner_text()
    check("report (English): left to right with the English heading and summary",
          report.get_attribute("dir") == "ltr" and report.get_attribute("lang") == "en"
          and "Listing Readiness Assessment Report" in en_text and body["summary_en"] in en_text,
          en_text[:120])
    check("report (English): the same score as the Arabic report", f"{gauge:g}%" in en_text, f"{gauge}")
    with en_page.expect_download(timeout=60000) as info:
        en_page.get_by_role("button", name="Download report (PDF)").click()
    en_download = info.value
    en_target = OUT / "downloaded_report_en.pdf"
    en_download.save_as(str(en_target))
    with pymupdf.open(stream=en_target.read_bytes(), filetype="pdf") as pdf:
        en_pdf = "".join(pg.get_text() for pg in pdf)
    check("PDF (English): English file name, headings and the same score",
          en_download.suggested_filename.startswith("Readiness-Report-") and "1. Executive summary" in en_pdf
          and "Appendix A: Compliance matrix" in en_pdf and f"{gauge:g}%" in en_pdf.replace(" ", ""),
          en_download.suggested_filename)
    en_context.close()

    # ---------------------------------------------------------------- settings route, landing page
    page.goto(f"{APP}/settings")
    page.wait_for_load_state("networkidle")
    check("/settings redirects to the home page", page.url.rstrip("/").endswith("/dashboard"), page.url)
    context.close()

    anon = browser.new_context(viewport={"width": 1366, "height": 900})
    landing = anon.new_page()
    landing.on("console", lambda m: console_errors.append(f"{m.type}: {m.text}") if m.type == "error" else None)
    landing.goto(f"{APP}/")
    landing.wait_for_load_state("networkidle")
    check("landing page has no «بالضبط»", "بالضبط" not in landing.inner_text("body"))
    anon.close()

    # ---------------------------------------------------------------- mobile
    context, page = new_page(browser, 390, 800, sidebar="true")  # a stored "open" must not open it on mobile
    page.goto(f"{APP}/result?id={AID}")
    page.wait_for_selector("[role=progressbar]")
    toggle = page.get_by_role("button", name="إظهار/إخفاء القائمة")
    check("mobile: closed by default", toggle.get_attribute("aria-expanded") == "false")
    toggle.click()
    page.wait_for_timeout(400)
    backdrop = page.locator("div.bg-overlay\\/50")
    check("mobile: opens over the content with a dimmed backdrop",
          toggle.get_attribute("aria-expanded") == "true" and backdrop.count() == 1
          and page.evaluate("getComputedStyle(document.querySelector('main')).marginInlineStart") == "0px")
    page.keyboard.press("Escape")
    check("mobile: Esc closes it", toggle.get_attribute("aria-expanded") == "false")
    toggle.click()
    page.wait_for_timeout(400)
    page.mouse.click(30, 400)  # the backdrop, outside the sidebar (the sidebar is on the right in RTL)
    check("mobile: a click outside closes it", toggle.get_attribute("aria-expanded") == "false")
    toggle.click()
    page.wait_for_timeout(400)
    page.locator("#app-sidebar >> text=الفجوات").click()
    page.wait_for_url(re.compile(r"/gaps"))
    check("mobile: choosing a link closes it", toggle.get_attribute("aria-expanded") == "false")
    page.screenshot(path=str(OUT / "ui_mobile_gaps.png"), full_page=False)
    context.close()
    browser.close()

real_errors = [e for e in console_errors if "favicon" not in e]
check("no console errors", not real_errors, "; ".join(real_errors[:5]))
failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
sys.exit(1 if failed else 0)
