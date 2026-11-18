"""Translate the fixed English texts a company reads (item titles, regulation paragraphs) into Arabic, once.

The English 2026 text stays the source of truth. The model also gets the official Arabic text of the same
article (data/arabic_reference.json) as a wording reference and the official terms (data/arabic_glossary.json).
Every answer is checked by app.ai.arabic.check_translation (numbers kept, official terms used); a failed answer is
retried with the problems listed, and after 3 failures the text is left out, so the system shows the English.

Run from backend/ (needs OPENAI_API_KEY in .env):  python -m scripts.build_arabic_texts
Writes data/arabic_texts.json and prints every text that could not be translated.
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


def rows():
    ws = openpyxl.load_workbook(CHECKLIST, read_only=True)["Readiness Checklist"]
    it = ws.iter_rows(values_only=True)
    head = list(next(it))
    ix = {k: head.index(k) for k in head if k}
    for r in it:
        if r[ix["evaluated_by"]] in ("MODEL", "DOC", "CODE") and r[ix["required_at"]] != "WITH_ADVISORS":
            yield {k: r[i] for k, i in ix.items()}


def main():
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    client = make_client(args.model)
    references = json.loads((DATA / "arabic_reference.json").read_text(encoding="utf-8"))["items"]

    jobs = []  # (kind, key, english, reference)
    for r in rows():
        cid = r["Checklist ID"]
        ref = references.get(cid, "")
        jobs.append(("items", cid, r["Condition Text"], ref))
        if r["evaluated_by"] == "MODEL":
            for e in split_elements(cid, r["regulation_text"]):
                if e.role == "element":
                    jobs.append(("elements", f"{cid}|{e.id}", e.text, ref))

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        answers = list(pool.map(lambda j: translate(client, args.model, j[2], j[3]), jobs))

    out = {"version": ARABIC_VERSION, "model": args.model, "items": {}, "elements": {}}
    failed = []
    for (kind, key, english, _), (arabic, problems) in zip(jobs, answers):
        if arabic:
            out[kind][key] = {"en": english, "ar": arabic}
        else:
            failed.append((key, problems))
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Translated {len(jobs) - len(failed)}/{len(jobs)} texts -> {OUT}")
    for key, problems in failed:
        print(f"  NOT translated (English kept): {key}: {'; '.join(problems)}")
    sys.exit(0)


if __name__ == "__main__":
    main()
