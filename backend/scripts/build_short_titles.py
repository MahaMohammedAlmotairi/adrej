"""Write a short Arabic title (at most 8 words) for every scored requirement, once, into data/short_titles.json.

The gaps list and the PDF show this title on each row; the full regulation text stays in the details. A short title
only summarizes the requirement, so it is the same for every company and is written here once, never per analysis.
This script is the ONLY place it is generated: the evaluation prompt (app/ai/prompts.py) and the Arabic step
(app/ai/arabic.py) are not changed, and an analysis makes no extra call for it.

Input per requirement: its English text (checklist v8, condition_text, the source of truth) and its official Arabic
text (data/arabic_texts.json). Every answer is checked in code; a failed answer is retried with the problems listed,
and after 3 failures the requirement is left out, so the system shows the fallback (the beginning of the regulation
text and "…", app/services/short_titles.py).

Checks: Arabic, 1-8 words, no number that is not in the requirement's own text, none of the status or judgement
words (a title names the requirement, it never says whether a company meets it).

Run from backend/ (needs OPENAI_API_KEY in .env):  python -m scripts.build_short_titles
"""

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv

from app.ai.arabic import glossary_prompt, item_title_ar
from app.ai.evaluator import DEFAULT_MODEL, make_client
from app.services.short_titles import SHORT_TITLE_MAX_WORDS, SHORT_TITLES_PATH, word_count
from app.settings import ENV_PATH
from scripts.import_checklist import load_rows

VERSION = "st1"
ATTEMPTS = 3

PROMPT = f"""You write a short Arabic title for one requirement of the Saudi Capital Market Authority's regulations.
The title is shown on one line of a list; the full requirement text is shown under it.

Rules:
1. At most {SHORT_TITLE_MAX_WORDS} Arabic words. A noun phrase that names the subject of the requirement, for
   example «القوائم المالية المراجعة لثلاث سنوات».
2. Only summarize the requirement. Add no information that is not in it, and no judgement: never say whether a
   company meets it, never use words such as مستوفى، غير مستوفى، مخالفة، نقص، فجوة، يجب.
3. Use the official Arabic terms given below, and the wording of the official Arabic text, for every term you use.
4. Keep any number exactly as in the requirement, in Western digits. Use no number that is not in the requirement.
5. No full stop, no quotation marks, no article or paragraph numbers.

Answer with JSON: {{"title": "<the Arabic title>"}}."""

SCHEMA = {
    "type": "object",
    "properties": {"title": {"type": "string"}},
    "required": ["title"],
    "additionalProperties": False,
}

JUDGEMENT_WORDS = ("مستوف", "مخالف", "فجوة", "نقص", "يجب", "لم ي", "غير متوفر")
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def check_title(title: str, english: str, arabic: str) -> list[str]:
    """Problems with a short title; an empty list means it can be used."""
    problems = []
    title = title.strip()
    if not re.search("[؀-ۿ]", title):
        return ["no Arabic text"]
    if word_count(title) > SHORT_TITLE_MAX_WORDS:
        problems.append(f"{word_count(title)} words, the limit is {SHORT_TITLE_MAX_WORDS}")
    source_numbers = set(re.findall(r"\d+", f"{english} {arabic}".translate(_ARABIC_DIGITS)))
    extra = [n for n in re.findall(r"\d+", title.translate(_ARABIC_DIGITS)) if n not in source_numbers]
    if extra:
        problems.append(f"numbers not in the requirement: {', '.join(extra)}")
    judged = [w for w in JUDGEMENT_WORDS if w in title]
    if judged:
        problems.append(f"judgement or status words: {', '.join(judged)}")
    if re.search(r"[.\"«»]", title):
        problems.append("punctuation or quotation marks")
    return problems


def write_title(client, model: str, checklist_id: str, english: str, arabic: str) -> tuple[str | None, list[str]]:
    message = (
        f"{PROMPT}\n\nOFFICIAL TERMS:\n{glossary_prompt([english]) or '(none)'}\n\n"
        f"REQUIREMENT {checklist_id} (English, the source of truth):\n{english}\n\n"
        f"OFFICIAL ARABIC TEXT:\n{arabic}"
    )
    problems: list[str] = []
    for _ in range(ATTEMPTS):
        prompt = message if not problems else f"{message}\n\nYOUR LAST TITLE WAS REJECTED: {'; '.join(problems)}"
        response = client.responses.create(
            model=model,
            input=prompt,
            reasoning={"effort": "low"},
            store=False,  # same rule as every OpenAI call in Adrej (docs/DECISIONS.md, Security and privacy)
            text={"format": {"type": "json_schema", "name": "short_title", "schema": SCHEMA, "strict": True}},
        )
        title = json.loads(response.output_text)["title"].strip()
        problems = check_title(title, english, arabic)
        if not problems:
            return title, []
    return None, problems


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()
    load_dotenv(ENV_PATH)

    scored = [r for r in load_rows() if (r.get("evaluated_by") or "") != "INFO"]
    jobs = [(r["checklist_id"], r.get("condition_text") or "", item_title_ar(r["checklist_id"]) or "") for r in scored]
    client = make_client(args.model)
    with ThreadPoolExecutor(max_workers=8) as pool:
        answers = list(pool.map(lambda job: write_title(client, args.model, *job), jobs))

    items, failed = {}, []
    for (checklist_id, *_), (title, problems) in zip(jobs, answers):
        if title:
            items[checklist_id] = title
        else:
            failed.append((checklist_id, problems))
    SHORT_TITLES_PATH.write_text(
        json.dumps({"version": VERSION, "model": args.model, "items": items}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"{len(items)}/{len(jobs)} short titles written to {SHORT_TITLES_PATH.name}.")
    for checklist_id, problems in failed:
        print(f"  left out (fallback shown): {checklist_id}: {'; '.join(problems)}")
    return 0 if items else 1


if __name__ == "__main__":
    sys.exit(main())
