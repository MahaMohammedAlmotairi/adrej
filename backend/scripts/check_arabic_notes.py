"""Measure the Arabic note translation (app.ai.arabic.translate_notes) on recorded runs, before the backend uses it.

Takes the notes of every gap element (partly, violated, missing, not_shown) in the v11.2 element CSVs in
results/, translates them item by item exactly as the backend would, and reports how many pass the code checks
(numbers kept, official terms used). Writes results/arabic_notes_<stamp>.csv with English, Arabic and any
problems, for the human review of a sample. The evaluation itself is not run again.

Run from backend/:  python -m scripts.check_arabic_notes
"""
import csv
import glob
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv

from app.ai.arabic import check_translation, translate_notes
from app.ai.evaluator import DEFAULT_MODEL, make_client

BACKEND = Path(__file__).resolve().parents[1]
GAPS = {"partly", "violated", "missing", "not_shown"}


def main():
    load_dotenv(BACKEND / ".env")
    files = sorted(glob.glob(str(BACKEND / "results" / "*_v11.2_x1_*_elements.csv")))
    if not files:
        raise SystemExit("No v11.2 element CSVs in results/. Run the v11.2 regression first.")
    items = defaultdict(dict)  # (file, test_id) -> element id -> English note
    for f in files:
        for row in csv.DictReader(open(f, encoding="utf-8-sig")):
            if row["final"] in GAPS and row["note"]:
                items[(Path(f).name.split("_")[0], row["test_id"])][row["element"]] = row["note"]
    client = make_client(DEFAULT_MODEL)

    def run(key):
        error = None
        for attempt in range(4):  # connection drops and rate limits are retried, with a growing wait
            try:
                return key, translate_notes(client, items[key]), None
            except Exception as exc:  # report and go on
                error = f"{type(exc).__name__}: {exc}"
                time.sleep(5 * (attempt + 1))
        return key, {}, error

    with ThreadPoolExecutor(max_workers=4) as pool:
        answers = list(pool.map(run, items))

    errors = sum(1 for _, _, error in answers if error)
    if errors == len(answers):
        raise SystemExit(f"Every call failed ({answers[0][2]}). Check the internet connection and the OpenAI credit, "
                         "then run this again. Nothing was saved.")

    out = BACKEND / "results" / f"arabic_notes_{time.strftime('%Y%m%d_%H%M%S')}.csv"
    total = passed = 0
    with open(out, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["set", "test_id", "element", "english", "arabic", "shown_in"])
        for (key, arabic, error) in answers:
            for eid, english in items[key].items():
                total += 1
                ar = arabic.get(eid, "")
                passed += bool(ar)
                w.writerow([key[0], key[1], eid, english, ar, "Arabic" if ar else f"English ({error or 'failed checks'})"])
    print(f"Notes translated and passing the checks: {passed}/{total} = {passed / total:.1%}")
    if errors:
        print(f"Items whose call failed after 4 tries (kept English, not a translation failure): {errors}")
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()
