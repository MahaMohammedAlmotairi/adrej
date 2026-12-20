# Adrej: decisions log

The team's record of the decisions behind Adrej and the reason for each, with the evaluation results they rest on.
Setup, commands and the system's structure are in `README.md`; the AI module's contract is in
`backend/app/ai/README.md`. Dates are 2026.

## Scope

- Limited Liability Companies (LLC) preparing for an IPO on the Main Market only (Nomu / Parallel Market excluded).
- Regulation: ROSCO Parts 1, 4 and 7 (continuing obligations kept), the Listing Rules and the Corporate Governance
  Regulations. The readiness checklist was narrowed from 420 to 291 atomic items after scoping; the final file is
  `backend/data/Adrej_CMA_Readiness_Checklist_v8.xlsx` (282 rows: 34 scored, 21 later steps with advisors, the rest
  INFO). Coverage is recorded article by article in its "Coverage Matrix" sheets.
- Adrej is a pre-advisor assessment: rows that need advisors, an underwriter or filing forms (`required_at =
  WITH_ADVISORS`) are not scored and appear in the report as next steps (roadmap).

## Key design decisions

- **Joint stock company prerequisite.** "The issuer must be a joint stock company" (CHK-045) is a mandatory first step
  shown to every LLC, not a scored item. The LLC-to-JSC conversion falls under the Companies Law (Ministry of
  Commerce), not the CMA, so there is no AI module for it: a static information page, and Future Work.
- **No vector database.** Each requirement names the document type that proves it (`evidence_document`), so the
  system selects the pages of that type with plain SQL. Semantic search could miss the page with the evidence.
- **Who checks each row** (`evaluated_by`): MODEL (the LLM reads the pages), DOC (code checks the document type was
  uploaded), CODE (code compares a profile answer with the CMA threshold), INFO (not scored, never sent to the model).
  Rows with `applies_if` are scored only when the company says the condition applies.
- **Part 7 as three policy checks:** POL-01 disclosure policy, POL-02 insider trading / blackout policy, POL-03
  substantial-shareholder procedures. Rows with `parent_check = POL-0x` are what the policy must cover.
- **Readiness questions are step 1 of every new analysis** (questions, then documents, then analysis). The answers are
  saved on the company and pre-filled next time; a saved assessment keeps its statuses but not a copy of the answers.
- **Document type chosen by the user** from a list on upload. Only pre-advisor document types are offered and accepted
  (`get_allowed_document_types`); others get `422 document_type_not_allowed`. Automatic classification is Future Work.
- **Each assessment keeps the list of documents it was run on** (`assessment_documents`), because a new analysis
  replaces the company's documents.

## Scoring

- The model never decides a status or a score. Each element gets a verdict; code derives the row's status with a strict
  rule (decided 07-11): any violated element gives Not Met; all covered gives Met; some covered or partly gives
  Partially Met; otherwise any missing gives Not Met; otherwise Insufficient Evidence. The CMA has no partial
  compliance: Partially Met only shows progress in the score.
- Points: Met 1, Partially Met 0.5, Not Met and Insufficient Evidence 0. The two zeros are always reported apart.
- Groups and weights: ELIGIBILITY 35% (financial statements, operating history, working capital, executives'
  expertise, market value, public float); DOCS_GOVERNANCE 25%; POST_LISTING 20% (POL-01/02/03); SUBMISSION 20%
  (readiness to engage advisors). Group score = earned points / scoreable points; a group with nothing to score is
  left out and the other weights are scaled up.
- Levels: High >= 80%, Medium 50-79%, Low < 50%.
- Critical items: CHK-047 (operating history), CHK-048 (three years of audited financial statements) and CHK-052
  (working capital). If one is Not Met or Insufficient Evidence the level is Low whatever the percentage (Insufficient
  Evidence added 09-11: no proof of a mandatory condition cannot be Medium). Partially Met does not cap.

## AI evaluation method

Based on DeepLearning.AI, "Building Systems with the ChatGPT API", Evaluation part I (Andrew Ng). Adrej is
high-stakes (a wrong result misleads a company), so all five steps are used:

1. Tune the prompt on a handful of examples.
2. Add tricky examples as they appear; each gets an answer decided from the regulation text, never from the model.
3. Rerun the whole set after every change (regression) with `scripts/evaluate_test_set.py`; bump `PROMPT_VERSION`.
4. Tune only on development sets.
5. Run a hold-out company once with the frozen system; nothing is changed after seeing its result. If something is
   changed anyway, that set becomes development data and a new hold-out is needed.

Rules the team keeps:

- Write the pass criteria and the stopping rule **before** a run, not after seeing results.
- One change at a time, each tied to an error class seen on more than one company.
- When the model and the key disagree, judge it against the regulation text; fix the key if the key is wrong, never
  the prompt to match one case.
- Pass criteria (decided 07-11): no missed gaps (a missed gap tells a company it is ready when it is not), then status
  accuracy >= 85%, then fewer invented gaps, then more stable cases. With about 25 cases, one case is 4 points, so a
  one-case difference between two versions is noise.

Test companies are synthetic. Their documents were written by an agent that never saw the prompt, code or results;
each answer key was labelled blind by two independent AI agents, and disagreements were settled by two arbiters
against the regulation text.

## AI evaluation history

| Date | Version / run | Result | Decision |
|---|---|---|---|
| 07-11 | v10 vs v11 on Munjid (development) | Both 0 missed gaps, 92%; v10's error was systematic | v11 frozen (tag `prompt-v11-frozen`) |
| 07-11 | Hold-out 1, Barqan (gpt-6-luna) | 22/25 = 88%, 0 missed gaps | Pass |
| 07-11 | Model choice on Munjid and Barqan | gpt-6.1-sol 25/25 on both, 0 missed gaps | System model: gpt-6.1-sol, effort medium |
| 07-11 | Hold-outs 2-4 with sol (Nibras Arabic, Rimaal, Rafeef) | Rimaal 23/23 pass; Rafeef 20/23 = 87% pass; Nibras 17/22 = 77% fail | Nibras failed because the quote check rejected correct Arabic quotes |
| 09-11 | v11.1: Arabic quote check (letter-level fallback, Arabic quotes only) | English runs unchanged; Nibras 20/22 = 91%; 0 of 146 quotes with a changed word accepted | Adopted |
| 09-11 | Hold-out 5, Murooj (Arabic) | 23/25 = 92%; 1 missed gap in 1 of 3 runs (CHK-020) | Fail on the missed-gap criterion |
| 14-11 | Model comparison, 143 cases, v11.1, 3 runs | sol 95.1%, 0 missed gaps; claude-fable-5-2 94.4% but 18 missed gaps (too lenient); gpt-6-astra same errors as sol | Keep gpt-6.1-sol |
| 14-11 | v11.2: one run per item + CHK-020 guidance (pending approvals) | 135/143 = 94.4%, 0 missed gaps; about USD 0.5 per company instead of 1.3 | Adopted |
| 18-11 | Arabic output ar1 (official CMA terms, `check_translation`) | Fixed texts 151/151, notes 258/260 pass the checks | Adopted; the human review was waived, so the report does not say a person reviewed the Arabic |
| 26-11 | Hold-out 6, Madarij (Arabic) | 19/23 = 83%, 0 missed gaps | Fail on the 85% criterion |
| 26-11 | v11.3: CHK-049 guidance (review in progress) + "Any X must" scope rule | Seven sets: 0 missed gaps over 750 paragraphs; six older sets 135/143 = 94.4% | Adopted (current system) |
| 27-11 | Hold-out 7, Wiqaa (Arabic) | Statuses 25/25; 3 paragraphs turned to covered by the re-check (score unchanged) | Fail on the missed-gap criterion at paragraph level |
| 28-11 | v11.4: re-check prompt fix for hold-out 7's error | Error fixed, but 134/143 and 47 invented gaps | Not adopted; code kept on branch `v11.4-recheck`. Hold-out 8 (Rifd) stays unrun |

Other evaluation decisions:

- **Re-check kept** (19-11): with sol it changes verdicts almost always correctly and removes invented gaps.
- **Real company trial:** run once through the full app; Maha wrote the status key before the run. One labeller, so
  it is weaker evidence than the synthetic hold-outs.

## Arabic output

- The evaluation stays in English (the 2026 English text is the source of truth); `app/ai/arabic.py` adds Arabic after
  it and never changes a verdict, status or English text.
- Arabic wording must use the CMA's official terms (`data/arabic_glossary.json`, 81 terms). A text that drops or changes
  a number or misses an official term is rejected and shown in English.
- Fixed texts (titles, regulation paragraphs, next steps) are translated once into `data/arabic_texts.json`; the model's
  notes are translated per company. Known limit: the Arabic recommendation is one general sentence; only the English
  recommendation is specific.

## Readiness report

- The summary, strengths, highlights, general recommendation and roadmap are written by code from the saved results,
  never by the model, so they always match the scores.
- The PDF is printed on the server with Playwright (headless Chromium), chosen over WeasyPrint because it works on
  Windows without extra system libraries and renders Arabic better. In memory only, JavaScript off, network blocked.
- The report, on screen and as PDF, follows the interface language (Arabic or English).

## Security and privacy

- Every OpenAI call is sent with `store=False`. API data is not used for training by default; abuse-monitoring logs are
  kept up to 30 days. Zero data retention was not requested.
- API keys and the encryption key live only in `backend/.env`, which is never committed or shared.
- Encryption at rest (Fernet): uploaded PDFs and every database column with document text or model text about it. Not
  encrypted: file names, company name, profile answers, user emails. One key for all data; envelope encryption is
  Future Work. No HTTPS (local prototype).
- Every route under `/companies/{id}/` requires the signed-in user's own company; `POST /companies` was removed.
- Email OTP: only the latest code is valid; codes are never logged.
- Terms of use and privacy policy must be accepted (and are recorded with their version and language) before any
  upload, profile save or analysis.
- Errors: specific exceptions only; error messages and logs never hold document text, paths or library messages.
- The real company's files were seen by Maha only, with personal data redacted, never committed, deleted after the
  trial, and processed only by gpt-6.1-sol.

## Team workflow

- Every change reaches `main` through a reviewed Pull Request; nobody pushes to `main` directly.
- Before a commit: backend tests, frontend build and lint must pass.
- Never commit `.env`, `*.db`, `*.db.bak` or `backend/uploads/`.
- Merge, never rebase or force push, on a pushed branch; in a conflict, keep both sides' work.
- Commits carry the name of the team member who made them.
- Dhuha owns the email, OTP and authentication code; tell her before changing it.
