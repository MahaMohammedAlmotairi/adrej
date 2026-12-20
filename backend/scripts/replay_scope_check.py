"""Replay the v11.3 scope check on recorded element CSVs, offline (no API call).

v11.3 counts an element that starts with "Any <thing> ... must" as conditional, so a not_applicable verdict from the
model is kept for it (app/ai/elements.py, IMPLICIT_CONDITION). This script finds every recorded element whose
model verdict was not_applicable, decides it with the old rule and the new rule, and lists every element where the
two differ, with the answer key's verdict, so criterion (1) of v11.3 (docs/DECISIONS.md) can be checked:
only elements that start with "Any" may change, and no change may turn a keyed gap into a non-gap (missed gap).

Run from backend/:  python -m scripts.replay_scope_check results/*_elements.csv
"""
import csv
import glob
import sys
from pathlib import Path

import openpyxl

from app.ai.elements import (
    CONDITIONAL,
    IMPLICIT_CONDITION,
    OUT_OF_SCOPE,
    split_elements,
)

CHECKLIST = Path(__file__).resolve().parents[1] / "data" / "Adrej_CMA_Readiness_Checklist_v8.xlsx"
GAPS = {"partly", "violated", "missing", "not_shown"}


def element_texts() -> dict[tuple[str, str], str]:
    ws = openpyxl.load_workbook(CHECKLIST, read_only=True)["Readiness Checklist"]
    rows = ws.iter_rows(values_only=True)
    head = list(next(rows))
    ix = {k: head.index(k) for k in head if k}
    out = {}
    for r in rows:
        cid, reg = r[ix["Checklist ID"]], r[ix["regulation_text"]]
        if cid and reg and r[ix["evaluated_by"]] == "MODEL":
            for e in split_elements(cid, reg):
                out[(cid, e.id)] = e.text
    return out


def allowed(cid: str, text: str, new: bool) -> bool:
    scope = bool(OUT_OF_SCOPE.search(text))
    if cid.startswith("POL-"):
        return scope
    conditional = bool(CONDITIONAL.search(text)) or (new and bool(IMPLICIT_CONDITION.match(text)))
    return scope or conditional


def main() -> None:
    files = [f for pattern in sys.argv[1:] for f in glob.glob(pattern)] or sys.exit(__doc__)
    texts = element_texts()
    checked = changed = missed = other = 0
    for path in sorted(files):
        with open(path, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                if row.get("model_verdict") != "not_applicable":
                    continue
                cid, eid = row["checklist_id"], row["element"]
                text = texts.get((cid, eid))
                if text is None:
                    print(f"  ? no checklist text for {cid} {eid} in {Path(path).name}")
                    continue
                checked += 1
                old, new = allowed(cid, text, False), allowed(cid, text, True)
                if old == new:
                    continue
                changed += 1
                if not IMPLICIT_CONDITION.match(text):
                    other += 1
                accept = set((row.get("expected") or "").split("/")) - {""}
                new_final = "not_applicable" if new else "not_shown"
                is_missed = bool(accept) and accept <= GAPS and new_final not in GAPS
                missed += is_missed
                print(f"{Path(path).name} {row['test_id']} run {row['run']} {cid} {eid}: "
                      f"{row['final']} -> {new_final}, key {row.get('expected') or '-'}"
                      f"{'  MISSED GAP' if is_missed else ''}")
    print(f"\nnot_applicable verdicts checked: {checked}; changed by v11.3: {changed}; "
          f"changed without 'Any': {other}; new missed gaps: {missed}")


if __name__ == "__main__":
    main()
