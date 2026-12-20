# AI evaluator: contract for the backend

This module judges **one requirement against the pages of one uploaded document**.
The backend calls it once per requirement, stores the result, and computes the score itself.
The model never computes the score.

Model: `gpt-6.1-sol`, reasoning effort `medium` (`DEFAULT_MODEL`, `DEFAULT_EFFORT` in `evaluator.py`). Pass them as they are;
they are what was tested (docs/DECISIONS.md, "AI evaluation method").

## How it works (prompt v8 and later)

The model does **not** choose the status and does **not** write the gap.

1. `app/ai/elements.py` splits the row's `regulation_text` (verbatim CMA paragraphs) into **elements**: one per
   paragraph. A paragraph that only introduces a list is shown as context. The few exceptions are listed in that
   file with their reasons.
   Clauses that only apply to out-of-scope issuers or instruments (special purposes entities, foreign issuers,
   debt instruments) are removed from the element text by fixed patterns in that file.
2. The model gives each element a verdict (`covered`, `partly`, `violated`, `missing`, `not_shown`,
   `not_applicable`) with a verbatim quote.
3. The code checks every quote word for word in the pages. A verdict whose quote is not found becomes `not_shown`.
   A quote that joins passages of one page is accepted only if every passage (15+ characters) is on that page.
4. `not_applicable` is accepted only when the element's own text allows it: instruments outside the scope (debt
   instruments, convertible debt, sukuk, special purposes entities, foreign issuers) or a condition. For policy rows
   (POL-*) only the scope words count, because a policy must cover events even if they have not happened.
   v11.3: an element whose text starts with "Any <thing> ... must" counts as a condition (it applies only if such a
   thing exists), for example LR-04 6(b) "Any restriction on transferability ... must be approved". Check the
   effect on recorded runs offline with `python -m scripts.replay_scope_check results/*_elements.csv`.
5. Every element that would become a gap (`missing`, `not_shown`, `partly`) is searched for again by a second
   call. If it is found with a verified quote, the element counts as `covered`. This removes invented gaps.
6. The code derives the status: any `violated` -> Not Met; all `covered` -> Met; some `covered`/`partly` ->
   Partially Met; otherwise any `missing` -> Not Met; otherwise Insufficient Evidence.
7. The gap is the list of elements that are not covered, each with its article number and the regulation's own
   words, so a gap can never name something that is not in the regulation.

## How to call it

```python
from openai import OpenAI
from app.ai.elements import split_elements
from app.ai.evaluator import evaluate_requirement
from app.ai.guidance import guidance_for

client = OpenAI()  # reads OPENAI_API_KEY from the environment (.env)
elements = split_elements(row.checklist_id, row.regulation_text)   # regulation_text column of the checklist

result = evaluate_requirement(
    client,
    checklist_id=row.checklist_id,
    title=row.condition_text,
    elements=elements,
    document_type=row.evidence_document,
    pages=[(461, "page text ..."), (464, "page text ...")],
    guidance=guidance_for(row.checklist_id),   # the same guidance the test sets were run with
)
```

Pass `guidance=guidance_for(row.checklist_id)`. Five rows have guidance (CHK-020, CHK-047, CHK-049, CG-01, CG-02);
the others get "". The test sets are run with this same text (`evaluate_test_set` calls `guidance_for`), so
leaving it out is not the tested system. CHK-020 (v11.2) asks the model to look for approvals the pages state
are still pending; like every guidance it names no status. CHK-049 (v11.3) adds that interim statements whose
auditor review the pages say is still in progress are a part not yet shown, not a breach.

**One call per MODEL row (v11.2, decided 2026-11-14).** Call `evaluate_requirement()` once. The majority of 3
(`evaluate_requirement_majority()` in `app/ai/majority.py`) is no longer used by the backend: on the six test sets
one run gave 94.4% with 0 missed gaps, the same as the majority, at a third of the cost (about $0.5 per company).
The module stays for the test runner's stability report (`--repeat 3`).

Always go through `evaluate_requirement()`. Do not call the OpenAI API directly from the backend: the quote check,
the scope check, the topic check and the re-check happen inside it. The topic check (v10): the model says whether
the pages are the company's document on the requirement's topic; if not, "missing" becomes "not_shown", so a wrong
upload gives Insufficient Evidence instead of Not Met. The re-check (v10) sees the first call's note and does not
keep a gap that is only a detail fixed by the regulation, a power of the Authority or the Exchange, or resolution wording.
v11.4 tried limiting those exemptions to a detail inside an element (hold-out 7, ROSCO 70(d)); it fixed that error but did
not pass its no-regression criteria, so it was not adopted (branch v11.4-recheck; docs/DECISIONS.md).

Page numbers must be the real page numbers in the uploaded file, because the evidence page is shown to the user.

**Data handling.** Every OpenAI call is sent with `store=False`, so OpenAI keeps no copy of the request or the answer
as application state (nothing in Adrej reads a stored response back). API data is not used for training by
default; OpenAI's abuse-monitoring logs (up to 30 days) still apply. Tested in `tests/test_evaluator.py`.
In Adrej's own database the page text the evaluator reads, and the quotes, evidence, notes, gaps and
recommendations it returns (English and Arabic), are stored encrypted (`app/services/crypto.py`, Fernet) and
decrypted in memory when read; the module itself is unchanged and only ever sees plaintext in memory.

## Output: `ItemResult`

| Field | Type | Meaning |
| --- | --- | --- |
| `status` | `str` | Derived by code from the elements. **Use this one for scoring.** |
| `model_status` | `str` | The status the model's first answers alone would have given (for monitoring) |
| `elements` | `list[ElementResult]` | One per element: `id`, `text`, `model_verdict`, `verdict`, `page`, `quote`, `quote_verified`, `note`, `changed_by` (`quote check`, `scope check`, `topic check`, `re-check` or empty). Store one row per element: this is what the report shows. |
| `evidence_page`, `evidence_quote`, `quote_verified` | | The first verified quote, for a one-line summary |
| `downgraded` | `bool` | `True` when a quote check changed at least one element |
| `reasoning` | `str` | Count of element verdicts, e.g. "9 element(s): 3 covered, 6 missing." |
| `gap` | `str` | One line per element not covered: article, what is absent, the regulation's words (empty when `Met`) |
| `recommendation` | `str` | The articles to meet (empty when `Met`) |
| `prompt_version` | `str` | Currently `v11.3`; keep it so results from different versions are never mixed |
| tokens, `cost_usd`, `notes` | | Usage of both calls, estimated cost, code notes |

Offline tests (no API key): `python -m pytest -q tests`.

## Scoring (backend, from `status` only)

- Points: `Met` = 1, `Partially Met` = 0.5, `Not Met` and `Insufficient Evidence` = 0.
- Group score = points earned / scoreable points in the group.
- Overall = Eligibility 35% + Corporate documents & governance 25% + Post-listing readiness 20% + Readiness to engage advisors (SUBMISSION) 20%.
- Levels: High >= 80%, Medium 50-79%, Low < 50%.
- If CHK-047, CHK-048 or CHK-052 is `Not Met` or `Insufficient Evidence`, the level is capped at Low.
- Not scored: rows with `evaluated_by = INFO`, conditional rows (`applies_if`) that do not apply, CHK-045.
- Rows with `required_at = WITH_ADVISORS` are INFO too, but the report lists them as the company's next steps
  after it hires advisors (roadmap), not as gaps. Only MODEL rows are sent to the evaluator.

## Decided in code, not by the model

- Document presence checks (e.g. commercial registration certificate): uploaded with that document type or not.
- Whether a conditional requirement applies (date checks, e.g. interim statements).

## Not ready yet

- **Page selection.** The tests feed hand-picked pages. The backend still needs a way to pick the
  pages for each requirement (planned: SQLite FTS5 search over a `document_pages` table).
  Until then, the simplest option is to send all pages of the document whose type matches the
  requirement, which works for short documents but costs more for long ones.
- Scanned pages have no text and need OCR.

### Arabic quotes (v11.1)

Arabic PDF text extraction moves digits, brackets, punctuation and Latin words around on a line, so a quote copied in reading order is often not found character for character. When an Arabic quote fails the normal check, `_arabic_match` compares letters only: the quote is cut into runs of Arabic letters (or Latin letters); each run of 4 letters or more must appear in the page's letter skeleton, the longest run must have 15 letters or more, the runs must hold 80% of the quote's letters, and every number and negation word must appear within 20 characters of the text next to it. English quotes never use this fallback. Tested on 146 Arabic quotes: all accepted on their page; 0 accepted with one word replaced or a negation added; 6 of 228 accepted with a number changed (when the changed number appears next to the same text, as in dates).

## Arabic output (`app/ai/arabic.py`, ar1.2)

The evaluation stays in English (the measured system). After it, call:

```python
from app.ai.arabic import arabic_result
ar = arabic_result(client, row.checklist_id, result)   # never changes `result`; an API or reply error leaves the notes in English
# ar = {"title_ar", "status_ar", "gap_ar", "recommendation_ar", "notes_ar": {element_id: note}, "arabic_version"}
```

Store these next to the English fields and show them in the Arabic interface. Any text whose translation failed
its checks stays in English inside the Arabic fields (a gap line keeps its English note or regulation text).

- **Official wording.** `data/arabic_glossary.json` lists 81 English terms with the CMA's official Arabic term,
  each found in the CMA's official Arabic texts. Every translation must use them; `check_translation()` rejects a
  text that drops or changes a number or uses another word for a listed term.
- **Fixed texts** (item titles and regulation paragraphs) are translated once, with the official Arabic article
  as a wording reference (`data/arabic_reference.json`): `python -m scripts.build_arabic_texts` writes
  `data/arabic_texts.json`. Rerun it only when the checklist text changes.
- **Next steps** (ar1.2): the 21 `WITH_ADVISORS` titles shown as next steps in the report are translated with
  `python -m scripts.build_arabic_texts --next-steps`. It sends only titles not yet in `data/arabic_texts.json` and
  merges them in; the existing texts are never sent again or changed. The API returns them as `title_ar` on each
  next step (null when a title is not translated, so the English is shown).
- **Notes** (one sentence per gap element) are translated per company in one call per item, `store=False`.
  Measure on recorded runs with `python -m scripts.check_arabic_notes` (writes a CSV for review).
- An Arabic report of a recorded test run, built with `arabic_result` exactly as the backend does (the evaluation is
  not rerun): `python -m scripts.arabic_report --run results/<stem>.csv --test-set data/tests/<name>_test_set.json`
  writes `results/<stem>_arabic.html` and prints how many Arabic texts passed the checks.
- Quotes from the company's documents are never translated.
- **Short titles** (st1, 2026-11-27): the gaps list and the PDF show each requirement with a short Arabic title
  (at most 8 words). A short title only names the requirement, so it is the same for every company and is written
  ONCE, not per analysis: `python -m scripts.build_short_titles` asks the model (store=False, effort low) for each
  of the 34 scored requirements, given its English text (source of truth), its official Arabic text and the official
  terms, and checks every answer in code (Arabic, 1-8 words, no number not in the requirement, no status or
  judgement words); a rejected answer is retried twice with the problems listed, then left out. It writes
  `data/short_titles.json` (34/34 passed). **The evaluation prompt, its schema and the Arabic step are not changed**
  and an analysis makes no extra call: `app/services/short_titles.py` stores the title on each result when the
  assessment runs (`assessment_results.short_title_ar`), and the API returns `short_title`. When the stored title
  is missing, empty or too long (assessments saved before short titles), it uses the title in
  `data/short_titles.json`; only when that is missing too, the first 8 words of the regulation text and "…".
- Internal item codes such as POL-01 are not treated as numbers by the check. Paragraph letters in the Arabic
  regulation text use the official Arabic letters ((أ), (ب), ...).

## Other models (comparison only, not used by the system)

The system model stays `gpt-6.1-sol` (model comparison, 2026-11-14, in docs/DECISIONS.md: `claude-fable-5-2` missed 18
gaps, `gpt-6-astra` tied with sol). `evaluate_requirement` can also run Claude models (`model="claude-fable-5-2"`): the same
instructions, message and JSON schema go through the Anthropic Messages API (`output_config` with the effort and
the schema). Create the client with `make_client(model)`; it reads `ANTHROPIC_API_KEY` from `backend/.env`.
The OpenAI path is unchanged. Comparison runs: `python -m scripts.run_model_comparison --model <model> [--repeat 1]`.
