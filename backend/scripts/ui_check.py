"""Browser checks of the results pages, the gaps list, the PDF download and the sidebar, on test data only.

Checks (PASS/FAIL each): the status counts add up to the total; "not met" and "insufficient" are shown apart; the
heatmap and severity chart add up; "How was the score calculated?" equals the shown and the stored score; the
accordion (mouse and keyboard, aria-expanded) and the three filters; evidence with its file and page; the PDF
downloads directly with a valid file name, real text and the embedded font, without sidebar or button text; the
sidebar on desktop (full width when closed, charts follow, remembered after a refresh) and on mobile (closed by
default, overlay, Esc, click outside, link); /settings redirects home; the landing page; no console errors.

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

    # ---------------------------------------------------------------- dashboard
    context, page = new_page(browser, 1366, 900, sidebar="true")
    page.goto(f"{APP}/result?id={AID}")
    page.wait_for_selector("text=الملخص التنفيذي")
    page.wait_for_timeout(500)
    # The stacked bar's label: "مستوفى 21، مستوفى جزئيًا 5، غير مستوفى 4، معلومات غير كافية 0".
    bar_label = page.locator("#dash-status ~ [role=img]").get_attribute("aria-label")
    scored_counts = {part.rsplit(" ", 1)[0].strip(): int(part.rsplit(" ", 1)[1]) for part in bar_label.split("، ")}
    legend = " ".join(page.locator("#dash-status ~ ul li").all_inner_texts())
    check("legend shows the same counts as the bar", all(str(n) in legend for n in scored_counts.values()), legend.replace("\n", " "))
    total_text = page.locator("#dash-status ~ p").inner_text()
    total = int(nums(total_text)[0])
    others = sum(int(n) for n in nums(total_text)[1:])
    check("status counts add up to the total", sum(scored_counts.values()) + others == total == len(api_results),
          f"{scored_counts} + others {others} = {total}; API results {len(api_results)}")
    api_counts = {s: sum(r["status"] == s for r in api_results) for s in ("Not Met", "Insufficient Evidence")}
    check("not met and insufficient shown apart, matching the data",
          scored_counts.get("غير مستوفى") == api_counts["Not Met"]
          and scored_counts.get("معلومات غير كافية") == api_counts["Insufficient Evidence"], str(api_counts))
    heat = [int(t) for t in page.locator("#dash-heatmap ~ div table tbody td").all_inner_texts()]
    check("heatmap cells add up to the scored requirements", sum(heat) == sum(scored_counts.values()), f"sum {sum(heat)}")
    severity = [int(nums(t)[-1]) for t in page.locator("#dash-severity ~ ul li").all_inner_texts()]
    check("severity chart adds up to the gaps", sum(severity) == len(api_gaps), f"{severity} vs {len(api_gaps)} gaps")
    start = page.locator("#dash-start ~ ol li").all_inner_texts()
    check("start-with-these lists 3 gaps", len(start) == min(3, len(api_gaps)), " | ".join(s.replace("\n", " ") for s in start))

    button = page.get_by_role("button", name="كيف حُسبت الدرجة؟")
    check("formula link collapsed at first", button.get_attribute("aria-expanded") == "false")
    button.click()
    check("formula link expands (aria-expanded)", page.get_by_role("button", name="إخفاء طريقة الحساب").get_attribute("aria-expanded") == "true")
    formula = page.locator("p.font-semibold bdi").inner_text()
    formula_score = nums(formula)[-1]
    donut = nums(page.locator("svg[role=img] text").text_content())[0]
    check("formula result equals the displayed score and the stored score",
          formula_score == donut == body["overall_score"], f"formula '{formula}', donut {donut}, stored {body['overall_score']}")
    weight_cells = page.locator("table tbody tr td:nth-child(3)").first.inner_html()
    check("weights wrapped in <bdi dir=ltr>", "<bdi dir=\"ltr\"" in weight_cells, weight_cells[:80])
    page.screenshot(path=str(OUT / "ui_result.png"), full_page=True)
    check("no summary paragraph on the result page", page.locator("text=" + (body["summary"] or "@@none@@")[:30]).count() == 0)

    # Sidebar on desktop: close -> full width, charts follow; remembered after reload.
    bar_open = page.locator("#dash-status ~ [role=img]").bounding_box()["width"]
    toggle = page.get_by_role("button", name="إظهار/إخفاء القائمة")
    check("hamburger has aria-expanded true when open", toggle.get_attribute("aria-expanded") == "true")
    toggle.click()
    page.wait_for_timeout(450)
    main_margin = page.evaluate("getComputedStyle(document.querySelector('main')).marginInlineStart")
    bar_closed = page.locator("#dash-status ~ [role=img]").bounding_box()["width"]
    sidebar_box = page.locator("#app-sidebar").bounding_box()
    check("closed: sidebar hidden, content full width, chart wider",
          toggle.get_attribute("aria-expanded") == "false" and main_margin == "0px" and bar_closed > bar_open
          and (sidebar_box["x"] >= 1366 or sidebar_box["x"] + sidebar_box["width"] <= 0),
          f"margin {main_margin}, bar {bar_open:.0f} -> {bar_closed:.0f}px, sidebar x {sidebar_box['x']:.0f}")
    check("closed sidebar is inert (links not focusable)", page.locator("#app-sidebar").get_attribute("inert") is not None)
    page.reload()
    page.wait_for_selector("text=الملخص التنفيذي")
    check("closed state remembered after refresh",
          page.get_by_role("button", name="إظهار/إخفاء القائمة").get_attribute("aria-expanded") == "false")
    page.get_by_role("button", name="إظهار/إخفاء القائمة").click()
    page.wait_for_timeout(400)
    page.reload()
    page.wait_for_selector("text=الملخص التنفيذي")
    check("open state remembered after refresh",
          page.get_by_role("button", name="إظهار/إخفاء القائمة").get_attribute("aria-expanded") == "true")
    check("no Settings link in the sidebar", page.locator("#app-sidebar >> text=الإعدادات").count() == 0)

    # ---------------------------------------------------------------- gaps list
    page.goto(f"{APP}/gaps?id={AID}")
    page.wait_for_selector("[aria-controls] >> nth=1")
    rows = page.locator("li > h3 > button[aria-expanded]")
    check("one row per gap", rows.count() == len(api_gaps), f"{rows.count()} rows, {len(api_gaps)} gaps")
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

    # ---------------------------------------------------------------- report download
    page.goto(f"{APP}/report?id={AID}")
    page.wait_for_selector("text=تنزيل التقرير (PDF)")
    check("no print button", page.locator("text=طباعة").count() == 0)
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
        text = "".join(pg.get_text() for pg in pdf)
        fonts = {f[3] for pg in pdf for f in pg.get_fonts()}
        pages = pdf.page_count
        for i in range(pages):
            pdf[i].get_pixmap(dpi=70).save(str(OUT / f"live_pdf_p{i + 1}.png"))
    check("PDF is real text with the font embedded", data.startswith(b"%PDF-") and len(text) > 2000
          and any("IBMPlexSansArabic" in f for f in fonts), f"{pages} pages, {len(text)} chars, fonts {sorted(fonts)}")
    check("PDF has no sidebar, button or filter text",
          all(w not in text for w in ("إظهار/إخفاء القائمة", "تنزيل التقرير", "إلغاء التصفية", "تصفية الفجوات", "الإعدادات", "طباعة")))
    page.screenshot(path=str(OUT / "ui_report.png"))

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
    page.wait_for_selector("text=الملخص التنفيذي")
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
