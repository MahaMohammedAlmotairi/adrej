# AI evaluator: contract for the backend

This module judges **one requirement against the pages of one uploaded document**.
The backend calls it once per requirement, stores the result, and computes the score itself.
The model never computes the score.

## How to call it

```python
from openai import OpenAI
from app.ai.evaluator import evaluate_requirement

client = OpenAI()  # reads OPENAI_API_KEY from the environment (.env)

result = evaluate_requirement(
    client,
    requirement="Audited financial statements for at least the previous three financial years, under SOCPA-adopted standards",
    document_type="financial_statements",
    pages=[(461, "page text ..."), (464, "page text ...")],
    guidance="",  # optional: the requirement's checking steps, empty for most requirements
)
```

Always call `evaluate_requirement()`. Do not call the OpenAI API directly from the backend:
the quote check below happens inside this function, and skipping it removes the protection
against invented evidence.

## Inputs

| Argument | Type | Where it comes from |
| --- | --- | --- |
| `requirement` | `str` | Requirement text from the requirements table |
| `document_type` | `str` | The `evidence_document` value of the requirement (same values as the upload dropdown) |
| `pages` | `list[tuple[int, str]]` | `(page_number, page_text)` for the pages to check. Text extracted with PyMuPDF and normalised with `unicodedata.normalize("NFKC", ...)` |
| `guidance` | `str` | Optional checking steps for complex requirements (proposed new column in the requirements table) |
| `model` | `str` | Default `gpt-6-luna` |
| `reasoning_effort` | `str` | Default `low` |

Page numbers must be the real page numbers in the uploaded file, because the evidence page is
shown to the user.

## Output: `ItemResult`

Store these fields, one row per (evaluation, requirement):

| Field | Type | Meaning |
| --- | --- | --- |
| `status` | `str` | Final status after the quote check. One of `Met`, `Partially Met`, `Not Met`, `Insufficient Evidence`. **Use this one for scoring.** |
| `model_status` | `str` | What the model answered before the quote check |
| `evidence_page` | `int \| None` | Page the quote was found on (corrected by code if the model gave the wrong page) |
| `evidence_quote` | `str` | Exact quote from the document (empty when there is no evidence) |
| `quote_verified` | `bool` | `True` when the quote was found in the pages |
| `downgraded` | `bool` | `True` when the quote was not found and the status was forced to `Insufficient Evidence` |
| `reasoning` | `str` | Why the model chose the status (2-3 sentences, English) |
| `gap` | `str` | What is missing (empty when `Met`) |
| `recommendation` | `str` | What the company should do (empty when `Met`) |
| `model` | `str` | Model used |
| `prompt_version` | `str` | Prompt version (currently `v7`); keep it so results from different versions are never mixed |
| `input_tokens`, `cached_tokens`, `output_tokens` | `int` | Token usage |
| `cost_usd` | `float` | Estimated cost of the call |
| `notes` | `list[str]` | Code notes, e.g. "Page corrected from 453 to 454." (store as text) |

Raw JSON the model returns (for reference only; the backend receives `ItemResult`, not this):

```json
{
  "status": "Met",
  "evidence_page": 461,
  "evidence_quote": "In our opinion, the financial statements present fairly, in all material respects, ...",
  "reasoning": "...",
  "gap": "",
  "recommendation": ""
}
```

## Scoring (backend, from `status` only)

- Points: `Met` = 1, `Partially Met` = 0.5, `Not Met` and `Insufficient Evidence` = 0.
- Group score = points earned / scoreable points in the group.
- Overall = Eligibility 35% + Corporate documents & governance 25% + Post-listing readiness 20% + Readiness to engage advisors (SUBMISSION) 20%.
- Levels: High >= 80%, Medium 50-79%, Low < 50%.
- If CHK-047, CHK-048 or CHK-052 is `Not Met`, the level is capped at Low.
- Not scored: rows with `evaluated_by = INFO`, conditional rows (`applies_if`) that do not apply, CHK-045.
- The requirement sent to the evaluator is the row's `Condition Text`, then a blank line, `Regulation text:` and the
  row's `regulation_text` column (the verbatim CMA paragraphs). Prompt v7 tells the model that this text is the standard.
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
