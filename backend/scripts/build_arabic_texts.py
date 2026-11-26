"""Translate the fixed English texts a company reads (item titles, regulation paragraphs) into Arabic, once.

The English 2026 text stays the source of truth. The model also gets the official Arabic text of the same
article (data/arabic_reference.json) as a wording reference and the official terms (data/arabic_glossary.json).
Every answer is checked by app.ai.arabic.check_translation (numbers kept, official terms used); a failed answer is
retried with the problems listed, and after 3 failures the text is left out, so the system shows the English.

Run from backend/ (needs OPENAI_API_KEY in .env):  python -m scripts.build_arabic_texts
Writes data/arabic_texts.json and prints every text that could not be translated.

--next-steps (ar1.2): translates only the titles of the WITH_ADVISORS rows (the report's next steps; they have no
regulation elements) and MERGES them into the existing data/arabic_texts.json. Texts already in the file are never
sent again or changed: the script stops before writing if any existing entry would differ.
"""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import openpyxl
from dotenv import load_dotenv

from app.ai.arabic import ARABIC_VERSION, DATA, check_translation, glossary_prompt
from app.ai.elements import split_elements
from app.ai.evaluator import DEFAULT_MODEL, make_client

CHECKLIST = DATA / "Adrej_CMA_Readiness_Checklist_v8.xlsx"
OUT = DATA / "arabic_texts.json"

PROMPT = """You translate text from the Saudi Capital Market Authority's regulations from English into Arabic.

The English text is the source of truth: translate exactly what it says.
The OFFICIAL ARABIC REFERENCE below is the CMA's own Arabic text of the same article, read by OCR (it may contain
recognition errors such as # or stray digits, and may be an older version). Use it ONLY to choose the official
wording and phrasing. Where the English says something the reference does not, follow the English.

Rules:
1. Use EXACTLY the official Arabic term given for every English term in the list. Never use another word for it.
2. Keep every number exactly, in Western digits (21, 5%, 12). Keep references such as 65(a)(10) unchanged.
3. Add nothing, drop nothing. Formal Modern Standard Arabic, in the style of the reference.

Official terms:
{terms}

OFFICIAL ARABIC REFERENCE:
{reference}"""

SCHEMA = {"type": "object", "properties": {"arabic": {"type": "string"}}, "required": ["arabic"],
          "additionalProperties": False}


def translate(client, model, english: str, reference: str) -> tuple[str | None, list[str]]:
    message, problems = english, []
    for _ in range(3):
        response = client.responses.create(
            model=model, input=message, reasoning={"effort": "medium"}, store=False,
            instructions=PROMPT.format(terms=glossary_prompt([english]), reference=reference or "(none)"),
            text={"format": {"type": "json_schema", "name": "translation", "schema": SCHEMA, "strict": True}},
        )
        arabic = json.loads(response.output_text)["arabic"].strip()
        problems = check_translation(english, arabic)
        if not problems:
            return arabic, []
        message = f"{english}\n\nYour previous translation had these problems; fix them:\n- " + "\n- ".join(problems)
    return None, problems


def rows(next_steps: bool = False):
    """The scored rows (MODEL/DOC/CODE, not WITH_ADVISORS), or with next_steps only the WITH_ADVISORS rows."""
    ws = openpyxl.load_workbook(CHECKLIST, read_only=True)["Readiness Checklist"]
    it = ws.iter_rows(values_only=True)
    head = list(next(it))
    ix = {k: head.index(k) for k in head if k}
    for r in it:
        if not r[ix["Checklist ID"]]:
            continue
        with_advisors = r[ix["required_at"]] == "WITH_ADVISORS"
        if next_steps:
            if with_advisors:
                yield {k: r[i] for k, i in ix.items()}
        elif r[ix["evaluated_by"]] in ("MODEL", "DOC", "CODE") and not with_advisors:
            yield {k: r[i] for k, i in ix.items()}


def merge_next_steps(existing: dict, new_items: dict, version: str) -> dict:
    """Add new item titles to the existing file content without touching any text already in it."""
    clash = sorted(k for k in new_items if k in existing["items"])
    if clash:
        raise ValueError(f"already translated, not replaced: {clash}")
    merged = json.loads(json.dumps(existing))  # deep copy
    merged["items"].update(new_items)
    merged["version"] = version
    for kind in ("items", "elements"):
        for key, entry in existing[kind].items():
            if merged[kind][key] != entry:
                raise ValueError(f"existing {kind} entry would change: {key}")
    return merged


def main():
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--next-steps", action="store_true",
                        help="translate only the WITH_ADVISORS titles and merge them into the existing file")
    args = parser.parse_args()
    references = json.loads((DATA / "arabic_reference.json").read_text(encoding="utf-8"))["items"]
    existing = json.loads(OUT.read_text(encoding="utf-8")) if args.next_steps else None

    jobs = []  # (kind, key, english, reference)
    for r in rows(next_steps=args.next_steps):
        cid = r["Checklist ID"]
        ref = references.get(cid, "")
        if args.next_steps:
            if cid not in existing["items"]:
                jobs.append(("items", cid, r["Condition Text"], ref))
            continue
        jobs.append(("items", cid, r["Condition Text"], ref))
        if r["evaluated_by"] == "MODEL":
            for e in split_elements(cid, r["regulation_text"]):
                if e.role == "element":
                    jobs.append(("elements", f"{cid}|{e.id}", e.text, ref))
    if not jobs:
        sys.exit("Nothing to translate.")
    missing_refs = [key for _, key, _, ref in jobs if not ref]
    if missing_refs:
        print(f"Warning: no official Arabic reference for {missing_refs}")

    client = make_client(args.model)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        answers = list(pool.map(lambda j: translate(client, args.model, j[2], j[3]), jobs))

    translated = {"items": {}, "elements": {}}
    failed = []
    for (kind, key, english, _), (arabic, problems) in zip(jobs, answers):
        if arabic:
            translated[kind][key] = {"en": english, "ar": arabic}
        else:
            failed.append((key, problems))

    if args.next_steps:
        out = merge_next_steps(existing, translated["items"], ARABIC_VERSION)
    else:
        out = {"version": ARABIC_VERSION, "model": args.model, **translated}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Translated {len(jobs) - len(failed)}/{len(jobs)} texts -> {OUT}")
    for key, problems in failed:
        print(f"  NOT translated (English kept): {key}: {'; '.join(problems)}")
    sys.exit(0)


if __name__ == "__main__":
    main()
