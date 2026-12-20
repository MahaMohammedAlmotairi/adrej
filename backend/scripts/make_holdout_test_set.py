"""Build data/tests/holdout_test_set.json: the hold-out test (docs/DECISIONS.md, "AI evaluation method", step 5).

Unlike the Munjid development set, the cases are not hand-picked: there is one case for EVERY checklist row the
model evaluates (evaluated_by = MODEL) that applies to this company, and each case receives ALL pages of the
documents of the row's evidence type, as the backend will send them in real use.

The expected element verdicts come from data/tests/holdout/element_key.json: two reviewers labelled every element
blind (regulation text, verdict definitions and the pages only; never the model's answers), and their
disagreements were resolved against the regulation text. The expected status is derived from the primary
verdicts by the same code the evaluator uses.

Run this test ONCE with the frozen prompt. If the prompt is changed after seeing the result, this set becomes
development data and a new hold-out is needed.

A checklist row whose evidence type has no document at all is not a test case: the backend gives it Insufficient
Evidence without calling the model. Such rows are listed under "removed".

Run from backend/ after make_holdout_docs:  python -m scripts.make_holdout_test_set [--name holdout2]
(writes data/tests/<name>_test_set.json)
"""
import argparse
import json
from collections import Counter
from pathlib import Path

import openpyxl

from app.ai.elements import split_elements
from app.ai.evaluator import derive_status
from scripts.make_munjid_test_set import HINT  # the same checking hints as in the development runs

BACKEND = Path(__file__).resolve().parents[1]
CHECKLIST = BACKEND / "data" / "Adrej_CMA_Readiness_Checklist_v8.xlsx"
TESTS = BACKEND / "data" / "tests"
# Barqan's profile answers for the applies_if conditions, as its documents state them. Later companies carry
# their own in content.json (company.profile).
BARQAN_PROFILE = {"has_employee_share_plan": True, "has_material_restructuring": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="holdout")
    name = parser.parse_args().name
    ROOM, OUT = TESTS / name, TESTS / f"{name}_test_set.json"
    index = json.loads((ROOM / "index.json").read_text())
    key = json.loads((ROOM / "element_key.json").read_text(encoding="utf-8"))
    company_info = json.loads((ROOM / "content.json").read_text(encoding="utf-8"))["company"]
    company = company_info["name"]
    PROFILE = company_info.get("profile") or BARQAN_PROFILE
    removed = {}
    ws = openpyxl.load_workbook(CHECKLIST, read_only=True)["Readiness Checklist"]
    rows = ws.iter_rows(values_only=True)
    head = list(next(rows))
    ix = {k: head.index(k) for k in head if k}
    cases = []
    for r in rows:
        if r[ix["evaluated_by"]] != "MODEL":
            continue
        cid, cond = r[ix["Checklist ID"]], r[ix["applies_if"]]
        if cond and not PROFILE[cond]:
            continue
        dtype = r[ix["evidence_document"]]
        fed = [n for d in index if d["document_type"] == dtype for n in range(d["first_page"], d["last_page"] + 1)]
        if not fed:
            removed[cid] = f"no {dtype} document: Insufficient Evidence by code, the model is not called"
            continue
        tid = f"H{len(cases) + 1:02d}"
        judged = [e.id for e in split_elements(cid, r[ix["regulation_text"]]) if e.role == "element"]
        assert key["checklist_ids"][tid] == cid, (tid, "key was made for", key["checklist_ids"][tid], "not", cid)
        expected = {e: v["accept"] for e, v in key["cases"][tid].items()}
        assert sorted(expected) == sorted(judged), (tid, "key elements differ from the split", sorted(expected), judged)
        status = derive_status([v[0] for v in expected.values() if v[0] != "not_applicable"])
        cases.append({"test_id": tid, "checklist_id": cid, "score_group": r[ix["score_group"]], "kind": "full_company",
                      "requirement": r[ix["Condition Text"]], "document_type": dtype, "pages_fed": fed,
                      "expected_status": status, "evidence_page": None, "evidence_quote": "",
                      "reasoning": "Derived from the blind element key.", "confidence": "clear",
                      "guidance": HINT.get(cid, ""), "expected_elements": expected})
    data = {"source": f"Holdout_data_room.pdf (SYNTHETIC: fictional {company}, LLC planning a Main Market IPO)",
            "note": ("Hold-out test: documents written by an agent that never saw the prompt, element key labelled "
                     "blind. One case per MODEL row, all pages of the evidence type. Run once with the frozen prompt."),
            "checklist_version": "v8",
            "statuses": ["Met", "Partially Met", "Not Met", "Insufficient Evidence"],
            "cases": cases, "removed": removed}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(len(cases), "cases", dict(Counter(c["expected_status"] for c in cases)), "| removed:", removed)
    for c in cases:
        print(f"  {c['test_id']} {c['checklist_id']:8} {c['expected_status']:22} {len(c['pages_fed'])} pages")


if __name__ == "__main__":
    main()
