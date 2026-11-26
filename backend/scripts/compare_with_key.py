"""Compare a saved assessment with a test set's answer key: is each MODEL result right?

The answer key (data/tests/<set>_test_set.json) was written by reviewers from the regulation text before any
run, never from what the model said. This script reads one assessment from adrej.db (nothing is called or
changed) and, for every case of the key, compares:

- the status (Met / Partially Met / Not Met / Insufficient Evidence) with the key's status;
- every element verdict with the verdicts the key accepts, counting the two errors that matter
  (the same rules as scripts/evaluate_test_set.py):
    missed gap:   the key says the element is a gap, the result says it is not (the dangerous error);
    invented gap: the result says the element is a gap, the key says it is not.

Rows the code checks (DOC and CODE) are not in the key: they depend on the uploads and the profile answers,
so they are listed at the end for you to check against what you entered.

Run from backend/ with the venv active, after an analysis of the test company's documents:

    python -m scripts.compare_with_key                       latest assessment, Rimaal (holdout3)
    python -m scripts.compare_with_key --assessment 3
    python -m scripts.compare_with_key --test-set data/tests/holdout4_test_set.json
"""

import argparse
import ast
import json
import sys
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.database import DATABASE_PATH
from app.models import Assessment

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_TEST_SET = BACKEND_DIR / "data" / "tests" / "holdout3_test_set.json"
GAP = {"partly", "violated", "missing", "not_shown"}


def accepted(case: dict) -> dict[str, list[str]]:
    """element id -> the verdicts the key accepts (stored as a dict, or as its text in older test sets)."""
    key = case.get("expected_elements") or {}
    return ast.literal_eval(key) if isinstance(key, str) else key


def compare(assessment: Assessment, cases: list[dict]) -> tuple[list[dict], list]:
    results = {r.checklist_id: r for r in assessment.results}
    rows = []
    for case in cases:
        result = results.get(case["checklist_id"])
        key = accepted(case)
        missed, invented = [], []
        for element in result.elements if result else []:
            want = key.get(element.element_id)
            if not want:
                continue
            if element.verdict not in GAP and all(v in GAP for v in want):
                missed.append(element.element_id)
            if element.verdict in GAP and not any(v in GAP for v in want):
                invented.append(element.element_id)
        rows.append({
            "id": case["test_id"], "checklist_id": case["checklist_id"], "expected": case["expected_status"],
            "got": result.status if result else "(not in this assessment)",
            "right": bool(result) and result.status == case["expected_status"],
            "missed": missed, "invented": invented,
        })
    keyed = {c["checklist_id"] for c in cases}
    by_code = [r for r in assessment.results if r.checklist_id not in keyed and r.requirement.evaluated_by != "MODEL"]
    return rows, by_code


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--assessment", type=int, help="assessment id (default: the latest completed one)")
    parser.add_argument("--test-set", type=Path, default=DEFAULT_TEST_SET)
    parser.add_argument("--db", type=Path, default=DATABASE_PATH)
    args = parser.parse_args()

    test_set = json.loads(args.test_set.read_text(encoding="utf-8"))
    engine = create_engine(f"sqlite:///{args.db.as_posix()}")
    with Session(engine) as db:
        if args.assessment:
            assessment = db.get(Assessment, args.assessment)
        else:
            assessment = db.scalars(select(Assessment).where(Assessment.status == "completed")
                                    .order_by(Assessment.id.desc())).first()
        if assessment is None or assessment.status != "completed":
            sys.exit("No completed assessment found (give --assessment with a completed one).")

        rows, by_code = compare(assessment, test_set["cases"])
        print(f"Assessment {assessment.id} ({assessment.overall_score}% {assessment.readiness_level}) "
              f"against {args.test_set.name}\n")
        print(f"{'case':5} {'item':8} {'key':22} {'result':22} ")
        for r in rows:
            mark = "OK" if r["right"] else "XX"
            extra = "".join([f"  missed gap: {', '.join(r['missed'])}" if r["missed"] else "",
                             f"  invented gap: {', '.join(r['invented'])}" if r["invented"] else ""])
            print(f"{r['id']:5} {r['checklist_id']:8} {r['expected']:22} {r['got']:22} {mark}{extra}")

        right = sum(r["right"] for r in rows)
        missed = sum(len(r["missed"]) for r in rows)
        invented = sum(len(r["invented"]) for r in rows)
        print(f"\nStatus right:  {right}/{len(rows)} = {100 * right / len(rows):.1f}%")
        print(f"Missed gaps:   {missed}   (must be 0: a missed gap tells a company it is ready when it is not)")
        print(f"Invented gaps: {invented}")
        print("\nChecked by code, not in the key (compare with your uploads and profile answers):")
        for r in by_code:
            print(f"  {r.checklist_id:8} {r.requirement.evaluated_by:5} {r.status}")
    engine.dispose()


if __name__ == "__main__":
    main()
