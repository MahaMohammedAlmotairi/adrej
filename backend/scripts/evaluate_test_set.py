"""Run the AI evaluator on a test set and measure how often it is right: the status and, where the test set
has an element answer key, every element verdict (so wrong and invented gaps are counted too).

Run from the backend/ folder with the venv active:

    python -m scripts.evaluate_test_set --pdf "C:\\path\\to\\Flynas_en.pdf"

Useful options:
    --verdicts "C:\\path\\to\\Adrej_Flynas_Test_Set_v2.xlsx"   use Maha's reviewed answers
    --model gpt-6.1-sol                                     compare another model
    --only T01,T04,N01                                      run a few cases only
    --repeat 3                                              run each case 3 times to check stability
    --workers 8                                             cases evaluated at the same time (default 8)
    --test-set data/tests/tanmiah_test_set.json             use another prospectus (default: Flynas)

Results are printed and saved as a CSV in backend/results/.
"""

import argparse
import csv
import json
import os
import sys
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import openai
import openpyxl
import pandas as pd
import pymupdf
from dotenv import load_dotenv
from openai import OpenAI

from app.ai.elements import split_elements
from app.ai.evaluator import DEFAULT_EFFORT, DEFAULT_MODEL, evaluate_requirement
from app.ai.prompts import PROMPT_VERSION, STATUSES

BACKEND_DIR = Path(__file__).resolve().parent.parent
TEST_SET_PATH = BACKEND_DIR / "data" / "tests" / "flynas_test_set.json"
RESULTS_DIR = BACKEND_DIR / "results"
VERDICT_SHEET = "Test cases"
VERDICT_COLUMN = "Maha's verdict"
CHECKLIST = BACKEND_DIR / "data" / "Adrej_CMA_Readiness_Checklist_v8.xlsx"
GAP = {"partly", "violated", "missing", "not_shown"}


def load_checklist() -> dict[str, tuple[str, str]]:
    """checklist_id -> (Condition Text, regulation_text) from the checklist."""
    ws = openpyxl.load_workbook(CHECKLIST, read_only=True)["Readiness Checklist"]
    rows = ws.iter_rows(values_only=True)
    head = next(rows)
    i, t, r = head.index("Checklist ID"), head.index("Condition Text"), head.index("regulation_text")
    return {row[i]: (row[t], row[r]) for row in rows if row[i]}


def load_pages(pdf_path: Path) -> list[str]:
    """Text of every page, normalised the same way as app.services.extractor."""
    with pymupdf.open(pdf_path) as doc:
        return [unicodedata.normalize("NFKC", page.get_text("text")) for page in doc]


def load_verdicts(xlsx_path: Path) -> dict[str, str]:
    """Reviewed answers from the spreadsheet; empty cells are skipped."""
    df = pd.read_excel(xlsx_path, sheet_name=VERDICT_SHEET, dtype=str).fillna("")
    if VERDICT_COLUMN not in df.columns:
        sys.exit(f"Column '{VERDICT_COLUMN}' not found in sheet '{VERDICT_SHEET}' of {xlsx_path}")
    verdicts = {}
    for _, row in df.iterrows():
        value = row[VERDICT_COLUMN].strip()
        if value in STATUSES:
            verdicts[row["Test ID"].strip()] = value
    return verdicts


CAUTION = {status: rank for rank, status in enumerate(STATUSES)}  # later in STATUSES = more cautious


def majority(answers: list[str]) -> str:
    """Most common answer; a tie goes to the more cautious status."""
    counts = Counter(answers)
    return max(counts, key=lambda s: (counts[s], CAUTION.get(s, 0)))


def print_stability(done: list[dict], repeat: int) -> None:
    """How often the model gives the same answer to the same case."""
    by_case: dict[str, list[dict]] = {}
    for r in done:
        by_case.setdefault(r["test_id"], []).append(r)
    unstable = [t for t, rs in by_case.items() if len({r["final"] for r in rs}) > 1]
    majority_right = sum(majority([r["final"] for r in rs]) == rs[0]["expected"] for rs in by_case.values())
    total = len(by_case)
    print(f"Stable cases (same answer every run): {total - len(unstable)}/{total}"
          + (f"  | unstable: {', '.join(unstable)}" if unstable else ""))
    print(f"Accuracy if we take the majority answer of {repeat} runs: "
          f"{majority_right}/{total} = {majority_right / total:.0%}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pdf", required=True, type=Path, help="Path to the prospectus PDF")
    parser.add_argument("--test-set", type=Path, default=TEST_SET_PATH,
                        help="Test set JSON (default: data/tests/flynas_test_set.json)")
    parser.add_argument("--verdicts", type=Path, help="Reviewed test set spreadsheet (optional)")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--effort", default=DEFAULT_EFFORT, help="Reasoning effort: none, low, medium, high")
    parser.add_argument("--only", help="Comma-separated test IDs to run")
    parser.add_argument("--workers", type=int, default=8,
                        help="Cases evaluated at the same time (default 8). Use 1 to run one by one.")
    parser.add_argument("--repeat", type=int, default=1,
                        help="Run each case this many times to see whether the answer is stable")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    load_dotenv(BACKEND_DIR / ".env")
    if not os.getenv("OPENAI_API_KEY"):
        sys.exit("OPENAI_API_KEY not found in backend/.env")
    if not args.pdf.exists():
        sys.exit(f"PDF not found: {args.pdf}")

    test_set_path = args.test_set if args.test_set.is_absolute() else BACKEND_DIR / args.test_set
    if not test_set_path.exists():
        sys.exit(f"Test set not found: {test_set_path}")
    test_set = json.loads(test_set_path.read_text(encoding="utf-8"))
    set_name = test_set_path.stem.replace("_test_set", "")
    cases = test_set["cases"]
    if args.only:
        wanted = {t.strip() for t in args.only.split(",")}
        cases = [c for c in cases if c["test_id"] in wanted]

    verdicts = load_verdicts(args.verdicts) if args.verdicts else {}
    pages = load_pages(args.pdf)
    checklist = load_checklist()
    client = OpenAI()

    repeat = max(args.repeat, 1)
    print(f"Test set: {set_name} | Model: {args.model} | effort: {args.effort} | prompt {PROMPT_VERSION} | "
          f"{len(cases)} cases x {repeat} run(s) | reviewed answers used for {len(verdicts)}\n")

    def run_case(case):
        title, regulation = checklist[case["checklist_id"]]
        fed = [(n, pages[n - 1]) for n in case["pages_fed"] if 1 <= n <= len(pages)]
        return evaluate_requirement(client, case["checklist_id"], title, split_elements(case["checklist_id"], regulation),
                                    case["document_type"], fed, model=args.model, reasoning_effort=args.effort,
                                    guidance=case.get("guidance", ""))

    # Every (case, run) is independent, so they run in parallel; each call and its checks are unchanged.
    # Results are then reported in the test set's order, as before.
    with ThreadPoolExecutor(max_workers=max(args.workers, 1)) as pool:
        futures = {(c["test_id"], run): pool.submit(run_case, c) for c in cases for run in range(1, repeat + 1)}

    rows, element_rows = [], []
    for case in cases:
        key = case.get("expected_elements", {})
        expected = verdicts.get(case["test_id"], case["expected_status"])
        answers = []
        for run in range(1, repeat + 1):
            try:
                result = futures[(case["test_id"], run)].result()
            except openai.OpenAIError as exc:
                answers.append("ERROR")
                rows.append({"test_id": case["test_id"], "run": run, "kind": case["kind"],
                             "expected": expected, "final": "ERROR", "correct": False, "error": str(exc)})
                continue
            answers.append(result.status)
            for e in result.elements:
                want = key.get(e.id)          # list of verdicts the answer key accepts
                # With two accepted readings (a judgment call), a gap is false or missed only if no accepted reading agrees.
                false_gap = bool(want) and e.verdict in GAP and not any(v in GAP for v in want)
                missed_gap = bool(want) and e.verdict not in GAP and all(v in GAP for v in want)
                element_rows.append({
                    "test_id": case["test_id"], "run": run, "checklist_id": case["checklist_id"], "element": e.id,
                    "expected": "/".join(want) if want else "", "model_verdict": e.model_verdict, "final": e.verdict,
                    "exact": e.verdict in want if want else "",
                    "gap_right": (not false_gap and not missed_gap) if want else "",
                    "false_gap": false_gap if want else "",
                    "missed_gap": missed_gap if want else "",
                    "changed_by": e.changed_by, "page": e.page, "quote_verified": e.quote_verified,
                    "quote": e.quote, "note": e.note,
                })
            rows.append({
                "test_id": case["test_id"], "run": run, "checklist_id": case["checklist_id"],
                "kind": case["kind"], "expected": expected,
                "expected_source": "Maha" if case["test_id"] in verdicts else "draft",
                "model_status": result.model_status, "final": result.status,
                "correct": result.status == expected,
                "downgraded": result.downgraded, "quote_verified": result.quote_verified,
                "evidence_page": result.evidence_page, "evidence_quote": result.evidence_quote,
                "reasoning": result.reasoning, "gap": result.gap, "recommendation": result.recommendation,
                "notes": " ".join(result.notes), "input_tokens": result.input_tokens,
                "cached_tokens": result.cached_tokens, "output_tokens": result.output_tokens,
                "cost_usd": round(result.cost_usd, 6), "error": "",
            })

        right = sum(a == expected for a in answers)
        mark = "OK " if right == repeat else ("XX " if right == 0 else "~~ ")
        if repeat == 1:
            print(f"{case['test_id']:4} {mark} expected {expected:22} got {answers[0]}")
        else:
            flag = "" if len(set(answers)) == 1 else "   UNSTABLE"
            print(f"{case['test_id']:4} {mark} {right}/{repeat} right | expected {expected:22} "
                  f"got {', '.join(answers)}{flag}")

    done = [r for r in rows if r["final"] != "ERROR"]
    if not done:
        sys.exit("\nNo case finished; nothing to summarise.")

    correct = sum(r["correct"] for r in done)
    print(f"\nAccuracy (all answers): {correct}/{len(done)} = {correct / len(done):.0%}")
    for kind in sorted({r["kind"] for r in done}):
        group = [r for r in done if r["kind"] == kind]
        print(f"  {kind:12} {sum(r['correct'] for r in group)}/{len(group)}")
    if repeat > 1:
        print_stability(done, repeat)
    keyed = [e for e in element_rows if e["expected"]]
    if keyed:
        n = len(keyed)
        print(f"\nElements with an answer key: {n}")
        print(f"  exact verdict right:          {sum(e['exact'] for e in keyed)}/{n} = "
              f"{sum(e['exact'] for e in keyed) / n:.0%}")
        print(f"  gap / no gap right:           {sum(e['gap_right'] for e in keyed)}/{n} = "
              f"{sum(e['gap_right'] for e in keyed) / n:.0%}")
        fg = [e for e in keyed if e["false_gap"]]
        mg = [e for e in keyed if e["missed_gap"]]
        print(f"  invented gaps (false gap):    {len(fg)}" + (f"  {sorted({e['test_id'] + ' ' + e['element'] for e in fg})}" if fg else ""))
        print(f"  missed gaps:                  {len(mg)}" + (f"  {sorted({e['test_id'] + ' ' + e['element'] for e in mg})}" if mg else ""))
        print("  verdicts changed by the code: " + str(dict(Counter(e["changed_by"] for e in element_rows if e["changed_by"]))))
    downgraded = sum(r["downgraded"] for r in done)
    print(f"Cases where a quote check overruled the model: {downgraded}")
    print("Mistakes (expected -> got):",
          dict(Counter(f"{r['expected']} -> {r['final']}" for r in done if not r["correct"])) or "none")
    print(f"Tokens: {sum(r['input_tokens'] for r in done)} in "
          f"({sum(r['cached_tokens'] for r in done)} cached), {sum(r['output_tokens'] for r in done)} out")
    print(f"Cost: ${sum(r['cost_usd'] for r in done):.4f}")

    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = RESULTS_DIR / f"{set_name}_{args.model}_{PROMPT_VERSION}_x{repeat}_{stamp}.csv"
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nSaved: {out}")
    if element_rows:
        out_e = out.with_name(out.stem + "_elements.csv")
        with out_e.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(element_rows[0]))
            writer.writeheader()
            writer.writerows(element_rows)
        print(f"Saved: {out_e}")


if __name__ == "__main__":
    main()
