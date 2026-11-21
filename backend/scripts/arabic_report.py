"""Arabic results report for one recorded test-set run, built the way the backend builds the Arabic fields.

Reads the two CSVs that scripts.evaluate_test_set wrote for a run (<stem>.csv and <stem>_elements.csv) and the
test set, then calls app.ai.arabic.arabic_result for every case, exactly as the backend does after an evaluation:
titles and regulation paragraphs come from data/arabic_texts.json, status labels are fixed, and the model's notes
are translated with translate_notes (store=False) and kept only if check_translation passes. The evaluation itself
is not run again and nothing in it is changed.

Writes results/<stem>_arabic.html (the report, right to left) and prints how many Arabic texts passed the checks.

Run from backend/ (needs OPENAI_API_KEY in .env for the notes):
  python -m scripts.arabic_report --run results/<stem>.csv --test-set data/tests/holdout6_test_set.json
"""
import argparse
import csv
import html
import json
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

import openpyxl
from dotenv import load_dotenv

from app.ai.arabic import STATUS_AR, VERDICT_AR, arabic_result, fixed_texts
from app.ai.elements import split_elements
from app.ai.evaluator import DEFAULT_MODEL, make_client

BACKEND = Path(__file__).resolve().parents[1]
CHECKLIST = BACKEND / "data" / "Adrej_CMA_Readiness_Checklist_v8.xlsx"


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def regulation_texts() -> dict[str, dict[str, str]]:
    """checklist id -> element id -> English element text (the text the model judged)."""
    ws = openpyxl.load_workbook(CHECKLIST, read_only=True)["Readiness Checklist"]
    rows = ws.iter_rows(values_only=True)
    head = list(next(rows))
    ix = {k: head.index(k) for k in head if k}
    out = {}
    for r in rows:
        if r[ix["evaluated_by"]] == "MODEL":
            out[r[ix["Checklist ID"]]] = {e.id: e.text for e in split_elements(r[ix["Checklist ID"]], r[ix["regulation_text"]])}
    return out


def main():
    load_dotenv(BACKEND / ".env")
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True, help="results/<stem>.csv written by evaluate_test_set (run 1 is used)")
    parser.add_argument("--test-set", required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL, help="model for the note translation")
    args = parser.parse_args()

    run_csv = Path(args.run)
    items = [r for r in read_csv(run_csv) if r.get("run", "1") == "1" and r["final"] != "ERROR"]
    elements = defaultdict(list)
    for e in read_csv(run_csv.with_name(run_csv.stem + "_elements.csv")):
        if e.get("run", "1") == "1":
            elements[e["test_id"]].append(e)
    test_set = json.loads(Path(args.test_set).read_text(encoding="utf-8"))
    company = test_set["source"]
    texts = regulation_texts()
    client = make_client(args.model)

    rows_html, notes_total, notes_ar, fixed_used, fixed_ar = [], 0, 0, 0, 0
    for item in items:
        cid = item["checklist_id"]
        els = [SimpleNamespace(id=e["element"], verdict=e["final"], note=e["note"],
                               text=texts.get(cid, {}).get(e["element"], ""))
               for e in elements[item["test_id"]]]
        result = SimpleNamespace(status=item["final"], gap=item["gap"], recommendation=item["recommendation"],
                                 elements=els)
        ar = arabic_result(client, cid, result)
        gaps = [e for e in els if e.verdict in VERDICT_AR]
        if gaps and result.status != "Met":
            notes_total += sum(1 for e in gaps if e.note)
            notes_ar += len(ar["notes_ar"])
        fixed = fixed_texts()
        fixed_used += 1 + len(gaps)
        fixed_ar += bool(fixed["items"].get(cid)) + sum(bool(fixed["elements"].get(f"{cid}|{e.id}")) for e in gaps)
        ok = item["correct"] == "True"
        expected_ar = STATUS_AR.get(item["expected"], item["expected"])
        rows_html.append(
            f'<section class="item"><h2>{html.escape(ar["title_ar"] or cid)} <span class="id">{cid}</span></h2>'
            f'<p class="st"><b>الحالة:</b> <span class="s">{html.escape(ar["status_ar"] or item["final"])}</span>'
            f' &nbsp; <span class="{"ok" if ok else "bad"}">مفتاح الإجابات: {html.escape(expected_ar)}'
            f'{" ✓" if ok else " ✗"}</span></p>'
            + (f'<div class="gap"><b>الفجوات:</b><br>{html.escape(ar["gap_ar"]).replace(chr(10), "<br>")}</div>'
               if ar["gap_ar"] else "")
            + (f'<p class="rec"><b>التوصية:</b> {html.escape(ar["recommendation_ar"])}</p>'
               if ar["recommendation_ar"] else "")
            + "</section>")

    right = sum(r["correct"] == "True" for r in items)
    page = f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<title>تقرير الجاهزية بالعربية</title><style>
body {{ font-family: "IBM Plex Sans Arabic", "Noto Naskh Arabic", Tahoma, sans-serif; max-width: 900px; margin: 24px auto;
  padding: 0 16px; color: #1e293b; background: #f6f8fc; line-height: 1.7; }}
h1 {{ color: #0f1f4b; }} .sum {{ background: #0f1f4b; color: #fff; border-radius: 12px; padding: 14px 18px; }}
.item {{ background: #fff; border-radius: 12px; padding: 14px 18px; margin: 14px 0; border-right: 6px solid #1e3a8a; }}
h2 {{ font-size: 18px; color: #0f1f4b; margin: 0 0 6px; }} .id {{ color: #64748b; font-size: 13px; direction: ltr; }}
.s {{ font-weight: 700; color: #1e3a8a; }} .ok {{ color: #15803d; }} .bad {{ color: #b91c1c; font-weight: 700; }}
.gap {{ background: #f1f5fb; border-radius: 8px; padding: 10px 12px; font-size: 14px; }}
</style></head><body>
<h1>تقرير جاهزية الطرح بالعربية</h1>
<div class="sum">الحالة مطابقة لمفتاح الإجابات في {right} من {len(items)} بنداً.
 النصوص الثابتة المعروضة بالعربية: {fixed_ar} من {fixed_used}.
 ملاحظات الفجوات المترجمة التي اجتازت الفحص: {notes_ar} من {notes_total}.</div>
<p>{html.escape(company)}</p>
{''.join(rows_html)}
</body></html>"""
    out = run_csv.with_name(run_csv.stem + "_arabic.html")
    out.write_text(page, encoding="utf-8")
    print(f"Status matches the key: {right}/{len(items)}")
    print(f"Fixed Arabic texts shown: {fixed_ar}/{fixed_used}")
    print(f"Gap notes translated and passing the checks: {notes_ar}/{notes_total}"
          + (f" = {notes_ar / notes_total:.1%}" if notes_total else ""))
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()
