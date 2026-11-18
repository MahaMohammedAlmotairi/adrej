# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository contents

This directory holds source documents for **Adrej: An AI-Powered IPO Readiness Evaluation System**, a CPIT 499 graduation project (Group 5, King Abdulaziz University, Spring 2026, supervised by Dr. Suhair Alshehri). Adrej lets companies build a profile, upload documents, and request an automated readiness evaluation: an LLM analyzes the documents against Capital Market Authority (CMA) regulatory requirements, identifies compliance gaps, generates a readiness score, and produces recommendations.

This directory **is the Adrej codebase**. The report and project reference documents (report drafts, the ROSCO PDF, `CMA_ROSCO_Structured.xlsx`, etc.) are kept separately in the `Graduation Project-Important` folder on the Desktop.

### Project documents (in `Graduation Project-Important` on the Desktop)

- `Cpit498-Report.docx` / `Cpit498-Report.pdf` / `Cpit498_Final_Report_Group5.pdf` — the graduation project report (drafts/final).
- `RULES_ON_THE_OFFER_OF_SECURITIES_AND_CONTINUING_OBLIGATIONS (3).pdf` — the CMA regulatory rules (ROSCO) the system evaluates companies against.
- `Adrej_CMA_Readiness_Checklist.xlsx` — original structured CMA readiness checklist (superseded in code by the `_with_evidence` version).
- `CMA_ROSCO_Structured.xlsx` — structured breakdown of ROSCO.

### Codebase

- `backend/` — FastAPI backend (`app/`), scripts (`scripts/`), and the checklist used by the code (`data/Adrej_CMA_Readiness_Checklist_v8.xlsx`).

### Backend commands (run from `backend/`)

- Activate venv: `.venv\Scripts\Activate.ps1` (PowerShell)
- Install deps: `pip install -r requirements.txt`
- Import checklist (idempotent upsert by checklist_id): `python -m scripts.import_checklist`
- Run server: `uvicorn app.main:app --reload` (Swagger UI at http://127.0.0.1:8000/docs)

## Git conventions

- Do NOT add `Co-Authored-By` trailers or any AI/Claude attribution to commit messages or PR descriptions. This is also enforced in `.claude/settings.json` (`attribution.commit` / `attribution.pr` set to empty).
- Every commit Claude makes for Maha is authored and committed as her: `Maha Almotairi <m.almohammed256@gmail.com>`,
  never as "Claude" or any other name. Set it in the repo (`git config user.name` / `user.email`), not per command.
- Commits are NOT signed (`git config commit.gpgsign false`): a signature from a tool's own key is not linked to
  her GitHub account and shows "Unverified". Her own unsigned commits show no badge; Claude's must look the same.
- Past commits are not rewritten to fix authorship or signatures (no rebase, amend of pushed commits or force push).

## Documentation rule

- Every change to behaviour, an interface or a decision updates, in the same commit, the README that describes it
  (`backend/app/ai/README.md` for the AI module, `README.md` for setup and structure) and the matching CLAUDE.md
  section. A README that still describes the old behaviour is a bug.

## Security measures (record for the report's Security section)

- 2026-11-17: every OpenAI call is sent with `store=False` (app/ai/evaluator.py, tested): OpenAI keeps no copy of
  company documents or answers as application state. API data is not used for training by default; abuse-monitoring
  logs are kept up to 30 days (OpenAI "Your data" page). Zero data retention needs OpenAI's approval: not requested.
- API keys live only in `backend/.env`, which is never committed; keys are never shared in chat or screenshots.
- The real company's files: confidential, seen by Maha only, personal data redacted before any upload, never
  committed to GitHub, deleted from the system after the evaluation; processed only by the system model
  (gpt-6.1-sol), never by a model with longer retention (claude-fable-5-2 requires 30-day retention).
- Backend routes under /companies/{company_id}/ require the signed-in user's own company (2026-11-09).

## Scope (narrowed)

- Target: Limited Liability Companies (LLC) preparing for IPO
- Market: Main Market only (Nomu / Parallel Market excluded from this phase)
- Regulatory scope: ROSCO Part 1, Part 4, and Part 7 only (Continuing Obligations kept)
- IPO readiness checklist narrowed from 420 to 291 atomic items after scoping

## Key design decisions

- The "issuer must be a joint stock company" condition is a mandatory first-step prerequisite shown to every LLC applicant. It is NOT scored as a normal pass/fail checklist item.
- No AI module for the LLC-to-JSC legal conversion (it falls under Saudi Companies Law via the Ministry of Commerce, not CMA/ROSCO). Instead: a static informational page, and it will be listed as Future Work in the report.
- No vector database. Filtering requirements by market type uses plain SQL, not semantic search.

## Tech stack

- Python, FastAPI (backend), React.js (frontend), SQLite (database), OpenAI API (document analysis)

## Decisions (scoring & evaluation)

### Checklist file

- The final checklist is `backend/data/Adrej_CMA_Readiness_Checklist_v8.xlsx` (282 rows: 34 scored, 21 later steps with advisors, the rest INFO). Earlier versions (`_with_evidence`, v5-v7) are superseded.
- `evidence_document` maps each item to the document type that proves it. The "Evidence Types" sheet lists all types.
- `evaluated_by` decides who checks a row: MODEL (LLM reads the pages), DOC (code checks the document type was uploaded), CODE (code compares a profile field), INFO (not scored, not sent to the model).
- Coverage of ROSCO 2026, the Listing Rules and the Corporate Governance Regulations is recorded article by article in the "Coverage Matrix" and "Coverage - ROSCO paragraphs" sheets.

### Items excluded from scoring

- Every row with `evaluated_by = INFO`: definitions, CMA process, debt instruments, already-listed or foreign issuers, Annex pointers, permissions, duplicates, and Part 7 items checked inside POL-01/02/03.
- Rows with `required_at = WITH_ADVISORS` (advisor appointment and licences, due diligence, prospectus, advisor letters, underwriting, filing-stage forms). Adrej is a pre-advisor assessment, so these are not scored; the report shows them as next steps (roadmap).
- Rows with `applies_if` set are scored only when the company says the condition applies.
- CHK-045 (must be a joint stock company) is the mandatory first step, not scored.

### Part 7 (continuing obligations)

- Not scored item by item. Evaluated as 3 checks: POL-01 disclosure policy, POL-02 insider trading / blackout policy, POL-03 substantial-shareholder procedures.
- Rows with `parent_check` = POL-0x are the coverage list: the LLM checks whether the policy covers each of them.

### Scoring

- Item points: Met = 1, Partially Met = 0.5, Not Met / Insufficient Evidence = 0.
- Each row's status is derived by code from element verdicts (prompt v8, `backend/app/ai/README.md`). Strict rule
  (decided 2026-11-07): any violated element -> Not Met; all covered -> Met; some covered or partly -> Partially Met;
  otherwise any missing -> Not Met; otherwise Insufficient Evidence. The CMA itself has no partial compliance:
  Partially Met only shows progress in the readiness score.
- Score groups and weights:
  - ELIGIBILITY (financial statements, operating history, working capital, senior executives' expertise, market value, public float): 35%
  - DOCS_GOVERNANCE (CR, articles of association, governance documents, board composition, committees, corporate approvals): 25%
  - POST_LISTING (POL-01/02/03): 20%
  - SUBMISSION = readiness to engage advisors (issuer representatives, list of directors and shareholders, group structure presentation, employee share scheme if it applies): 20%
- Each group score = earned points / scoreable points in that group. Overall score = weighted sum of group scores.
- Readiness levels: High >= 80%, Medium 50-79%, Low < 50%.
- Critical items: if CHK-047 (operating history), CHK-048 (3 years of audited financial statements), or CHK-052 (working capital) is Not Met or Insufficient Evidence, the overall level is capped at Low regardless of the percentage (Insufficient Evidence added 2026-11-09, Maha: no proof of a mandatory condition cannot be Medium). The message names the reason: not met, or no evidence found (check the right document was uploaded). Partially Met does not cap.
- SUPERSEDED 2026-11-14 by the single run decision (v11.2, one call per MODEL row; see below). Was: every MODEL row is evaluated 3 times and the majority status is kept, a tie going to the more cautious status (decided 2026-11-09, Maha): the test sets are scored the same way, so the delivered system is the measured one. `evaluate_requirement_majority()` in app/ai/majority.py; the test runner uses the same `majority_status()`. On the clean hold-outs a single run gave 196/213 = 92% and 1 missed gap; the majority 66/71 = 93% and 0. Cost about 3x (about USD 1.3 per company with gpt-6.1-sol).

### Document classification

- On upload, the user selects the document type from a dropdown using the evidence_document values (excluding "none").
- Automatic document classification by AI is listed as Future Work.

### Readiness report (backend side)

- The report's summary is written by code from the saved results (`app/services/report.py`, Arabic), never by the
  model, so it always matches the scores. It names the critical item that caps the level and why.
- Each assessment keeps the list of documents it was run on (`assessment_documents`), because starting a new
  analysis replaces the company's documents.
- `GET /assessments/{id}` returns the `WITH_ADVISORS` rows as `next_steps` (the roadmap), never scored.

## Evaluation workflow for the AI module (always follow)

Based on DeepLearning.AI, "Building Systems with the ChatGPT API", Evaluation part I (Andrew Ng).
Adrej is high-stakes (a wrong result misleads a company about its IPO readiness), so all five steps are required.

1. Tune the prompt on a handful of examples. (Done: early cases.)
2. Add tricky examples as they show up (wrong pages, conflicting documents, partial policies).
   Each one gets a known answer decided from the regulation text, never from what the model said.
3. Measure with `scripts/evaluate_test_set.py` and rerun the WHOLE set after every prompt change
   (regression testing). Bump `PROMPT_VERSION` on every change. Read the metrics in this order:
   missed gaps (must be 0), status accuracy (majority of 3 runs), invented gaps, stability.
4. Development set: `data/tests/munjid_test_set.json` (synthetic Munjid). Tuning on it is allowed.
   Missing so far: a full-company run over all 34 scored items (not hand-picked cases).
5. Hold-out test set: a second company whose files and answer key are made without looking at the
   prompt, labelled blind, and run ONCE with the frozen prompt. No prompt change after seeing its result;
   if the prompt changes anyway, that set becomes development data and a new hold-out is needed.
   The hold-out result is the number reported in the graduation report.

Pass criteria (decided 2026-11-07, before the v11 run). The video gives the principle (decide in advance,
stop when good enough, high-stakes systems need a hold-out); the numbers are Adrej's own choice:
- Missed gaps = 0 (a missed gap tells a company it is ready when it is not).
- Status accuracy, majority answer of 3 runs, >= 85%.
- Then fewer invented gaps, then more stable cases.
- With 25 cases one case is 4 points, so a difference of one case between two versions is noise, not proof
  (the video: telling 91% from 93% needs a larger set). Between versions within one case, keep the simpler one.
- Hold-out (step 5) is ready: `data/tests/holdout_test_set.json`, synthetic Barqan Cold Chain Logistics (75 pages,
  documents written by an agent that never saw the prompt; 25 cases = every MODEL row that applies, all pages of the
  evidence type; element key labelled blind by two reviewers, 113/116 agreed, 3 arbitrated). Run it ONCE with v11:
  `python -m scripts.evaluate_test_set --pdf data/tests/holdout/Holdout_data_room.pdf --test-set data/tests/holdout_test_set.json --repeat 3 --effort medium`
- HOLD-OUT RESULT (run once, 2026-11-07, v11, gpt-6-luna, effort medium, 3 runs) - the number for the report:
  PASS. Status accuracy 22/25 = 88% (majority of 3), 68/75 = 91% of all answers; missed gaps 0; elements exact
  320/348 = 92%, gap/no-gap right 94%, invented gaps 22; stable 21/25. Majority errors: H02 CHK-021 (Met ->
  Partially Met, same row and pattern as Munjid T18), H05 CHK-049 (Not Met -> Insufficient Evidence), H15 LR-04
  (Met -> Partially Met). Cost $0.079 for 75 evaluations. Frozen: no prompt change based on this result.
- Model comparison on Munjid (dev set, 2026-11-07, v11 unchanged, effort medium, 3 runs). Criteria set before the run:
  0 missed gaps, majority >= 92%, invented gaps <= 20. gpt-6.1-sol: PASS - 25/25 majority and 75/75 all answers, stable
  25/25, invented gaps 15, missed gaps 0 after the T19 66(a)(2) key fix (both arbiters: covered; partly also accepted).
  Cost $0.75 per 75 evaluations (luna $0.06). The re-check changed 5 verdicts with sol (0 with luna).
- gpt-6.1-sol on the Barqan hold-out (2026-11-07, v11, effort medium, 3 runs): status 25/25 = 100% (majority and
  all 75 answers), stable 25/25, missed gaps 0, elements exact 320/348 = 92%, invented gaps 28 (luna: 22), 26 of
  them 'partly' in H12 POL-01 (literal scope: subsidiaries, special assemblies, other distributions). Cost $1.03.
  Caveat: Barqan is not fully held out for sol (luna's errors on it motivated the model test); a clean hold-out
  for sol is still needed.
- DECIDED 2026-11-07 (Maha): the system model is gpt-6.1-sol at effort medium (DEFAULT_MODEL / DEFAULT_EFFORT in
  app/ai/evaluator.py; the test runner uses them by default). Next: clean hold-outs for sol (holdout2-4).
- HOLD-OUT 3 RESULT (Rimaal, group with subsidiaries + 2024 acquisition; run once 2026-11-07, v11, gpt-6.1-sol,
  effort medium, 3 runs): PASS. Status 23/23 majority, 69/69 all answers, stable 23/23, missed gaps 0, elements
  exact 330/339 = 97%, invented gaps 9 (all 'partly' in H10 POL-01, literal scope). One element skipped by the model
  (counted not_shown).
- HOLD-OUT 2 RESULT (Nibras, documents in ARABIC; run once 2026-11-07 after a first run stopped at H07 when the
  OpenAI credit ran out; v11, gpt-6.1-sol, effort medium, 3 runs): FAIL on the 85% criterion. Status majority 17/22
  = 77% (19/22 counting accepted second readings), 50/66 all answers, stable 21/22, missed gaps 0, elements exact
  308/336 = 92%, invented gaps 25 (15 in H09 POL-01, literal scope). Main cause: the QUOTE CHECK rejected 10 correct
  'covered'/'violated' verdicts (H05, H06, H15, H17, H21): Arabic PDF text extraction scrambles brackets, digits
  and word order on lines that mix right-to-left and left-to-right text, and the model quotes the text in reading
  order, so the quote is not found character for character. The model's own reading was right in those cases.
  Fix (not applied; it is a system change): match quotes on the letters of each run between brackets, digits and
  punctuation; validate it on Nibras (then development data) and a NEW Arabic hold-out.
- HOLD-OUT 4 RESULT (Rafeef, early-stage family LLC, many gaps; run once 2026-11-07, v11, gpt-6.1-sol, effort
  medium, 3 runs): PASS. Status majority 20/23 = 87% (22/23 counting accepted second readings), 60/69 all answers,
  stable 21/23, missed gaps 0, elements exact 173/186 = 93%, invented gaps 12. Errors, all stricter than the key:
  H14 CG-01 (model judged the current executive managers, the proposed board being unapproved), H16 CG-03 (draft
  bylaws unapproved; partly is an accepted reading), H23 CG-10 83(5) (code allows personal use of company vehicles
  with approval). H14 and H23 are arguable readings; not re-arbitrated.
- CLEAN HOLD-OUTS TOTAL for gpt-6.1-sol (Rimaal + Nibras + Rafeef): 60/68 = 88% majority (95% CI about 78-94%),
  English 43/46 = 93%, Arabic 17/22 = 77%; missed gaps 0 in every run. With Barqan: 85/93 = 91%.
- ARABIC QUOTE CHECK FIX: criteria written 2026-11-09 BEFORE any replay or run. Change = a fallback in find_quote
  used ONLY for quotes containing Arabic letters (English quotes go through the unchanged path). Pass if: (1) every
  English run CSV replays with zero changed verdicts; (2) Nibras replay (now development data) reaches majority
  >= 85% with 0 missed gaps; (3) false-accept tests give 0 accepts: every verified Arabic quote checked against
  the wrong pages, and every such quote with one word of its longest segment replaced. Then one real Nibras run,
  and the reportable Arabic number comes from a NEW Arabic hold-out.
- ARABIC QUOTE CHECK FIX RESULT (v11.1, offline replay of the recorded runs, 2026-11-09): criteria met. English
  runs (Munjid, Barqan x2, Rimaal, Rafeef): 0 changed verdicts. Nibras (now development data): 10 rejected quotes
  accepted, majority 20/22 = 91% (the 2 left are accepted second readings), missed gaps 0. False accepts: 0/146 with
  a word replaced, 0/146 with a negation added; residual 6/228 with a number changed (the new number sits next to
  the same text, as in dates). Next: one real Nibras run with v11.1, then a NEW Arabic hold-out.
- NIBRAS REAL RUN with v11.1 (development data now; 2026-11-09, gpt-6.1-sol, effort medium, 3 runs): majority
  20/22 = 91%, all 60/66, stable 22/22, missed gaps 0, elements exact 322/336 = 96%, invented gaps 11 (all H09
  POL-01), quote check overruled the model 0 times. The 2 misses (H05 Not Met, H20 Partially Met) are accepted
  second readings in the key. Matches the offline replay. Next: a NEW Arabic hold-out for the reportable number.
- HOLD-OUT 5 (second ARABIC company, synthetic group with subsidiaries, employee share plan, licences): criteria
  written 2026-11-09 before it exists: run ONCE with v11.1 / gpt-6.1-sol / medium; pass = majority >= 85% and 0
  missed gaps. Its result is the reportable Arabic number; no change to the system based on it.
- HOLD-OUT 5 RESULT (Murooj Al-Ghaim, Arabic group; run once 2026-11-09, v11.1, gpt-6.1-sol, effort medium, 3 runs):
  FAIL on the missed-gap criterion. Status majority 23/25 = 92% (25/25 counting accepted second readings: H05
  CHK-049 Not Met and H23 CG-08 Partially Met use only accepted element readings), 67/75 all answers, stable 23/25,
  elements exact 335/348 = 96%, invented gaps 12, quote check overruled the model 0 times. Missed gaps 1: H01
  CHK-020 element 17 in run 1 of 3 (the model quoted the partners' IPO approval and did not mention the employee
  share plan still awaiting the extraordinary general assembly, so the case came out Met instead of Partially Met).
  It is the element the two reviewers split on (both arbiters: partly); the key is not changed after the result.
  The backend runs each item once, so a miss in 1 of 3 runs can reach a real company: counted as a fail.
- FIRST FULL BACKEND RUN (Raghad's branch, Rimaal documents, one run, 2026-11-09, v11.1, guidance passed as ""):
  overall 82.8% High; 23 MODEL rows: 21 match the key, CHK-049 Partially Met (an accepted reading), CG-09
  Partially Met instead of Met (81(1): 'partly' because the audit committee reports only material matters to the
  board; literal-scope invented gap). Missed gaps 0. With the key's statuses the score would be about 81.4%, still
  High. The 11 DOC/CODE/not-applicable rows are as the profile and uploads say. Guidance moved to
  app/ai/guidance.py (guidance_for) so the backend sends the tested text; same text, checked against every test set.
- CLAUDE MODEL COMPARISON: criteria written 2026-11-12 BEFORE any Claude run (Maha chose both models and all six sets).
  Models: claude-sonnet-5-5 and claude-opus-5-5, effort medium, same prompt v11.1 text, same code checks, 3 runs,
  against the recorded gpt-6.1-sol runs. Sets: Munjid, Barqan, Rimaal, Nibras, Rafeef, Murooj (about 140 cases).
  No prompt change for Claude (the prompt was tuned with GPT models, so the comparison slightly favours sol; say so).
  Decision, in this order: (1) missed gaps at the majority level must be 0 on every set to be eligible; single-run
  missed gaps are the tie-breaker; (2) majority status accuracy over all cases, compared case by case (same cases,
  same key) with an exact McNemar test on the cases where only one model is right: a model is better only if
  p < 0.05 (two-sided), otherwise it is a tie (refined 2026-11-12, still before any run: a fixed "5 more cases" can
  be chance, e.g. 5 vs 0 discordant cases gives p = 0.06); (3) fewer invented gaps; (4) more stable cases;
  (5) cost per company and time. A tie keeps gpt-6.1-sol (already integrated and measured on more data).
  Single run instead of majority of 3 (added 2026-11-12, before any run, Maha agreed): the backend may switch to one
  run with the chosen model only if, over all six sets, EVERY single run has 0 missed gaps (about 420 answers) and
  single-run status accuracy is >= 85%. Even then the report states the bound: 0 in n answers means the miss rate is
  below about 3/n with 95% confidence (rule of three), not zero. One missed gap in any run keeps the majority of 3.
  CHANGED 2026-11-14, still before any Claude run (Maha): the candidates are the most capable model of each
  provider instead of Sonnet/Opus: claude-fable-5-2 (Anthropic, $8/$40 per MTok) and gpt-6-astra (OpenAI, $10/$50),
  each at effort medium, against the recorded gpt-6.1-sol runs. Same sets, same prompt v11.1, same rules above. Each
  candidate is compared with sol by McNemar; a candidate replaces sol only if it is eligible (rule 1) and better
  (rule 2). If both qualify, they are compared with each other by McNemar; a tie between them goes to the cheaper.
  Note for the real company: Fable 5.2 requires 30-day data retention at Anthropic (no zero retention by default).
  These six sets are then selection data. The real company's files (received 2026-11-12, not opened) become the next
  hold-out: answer key labelled blind before any run, run once with the chosen model, nothing changed after it.
- MODEL COMPARISON RESULT (2026-11-14, v11.1, effort medium, 3 runs, 143 cases, rescored against the current keys):
  gpt-6.1-sol: majority 136/143 = 95.1%, single 406/429, stable 139, missed gaps majority 0 / single 1 (Murooj H01
  el 17, run 1), invented gaps 29 (majority) / 87 (single), cost $6.04.
  claude-fable-5-2: NOT ELIGIBLE (rule 1). Majority 135/143 = 94.4%, stable 142, invented gaps 1 / 3, but missed
  gaps at the majority level 18 (Munjid T19 POL-01 x11, Nibras H09 POL-01 x6, Murooj H01 el 17), 54 single, the
  same elements in all 3 runs: it marks a disclosure item 'covered' while its own note says part is missing (for
  example 65(a)(10) "does not separately name unexpected termination"). Systematically lenient, the dangerous
  direction. Cost $54.50 (about 9x sol). McNemar vs sol: 2 vs 3 discordant, p = 1.0.
  gpt-6-astra: Murooj incomplete (OpenAI credit ran out: 51 of 75 answers are errors). On the 5 complete sets
  (118 cases) its majority answers are wrong on exactly the same 5 cases as sol: 0 discordant. Missed gaps 0 in
  all 357 completed answers, invented gaps 29 / 87 on the complete sets. Even if Astra got every Murooj case right,
  at most 2 discordant cases (sol's Murooj errors H05, H23) give p = 0.5: it cannot be better by rule 2.
  DECISION (rules written before the runs): neither candidate replaces sol; the system model stays gpt-6.1-sol at
  effort medium. The single-run rule applies to the chosen model, and sol had 1 single-run missed gap, so the
  backend keeps the majority of 3. Next: the real company's files as the hold-out.
- SINGLE RUN DECISION (2026-11-14, team): three runs per item triple the cost and time, and on the recorded sol
  runs they add almost nothing. Each sol run on its own: run 1 134/143 = 93.7% with 1 missed gap, runs 2 and 3
  136/143 = 95.1% with 0; the majority of 3 is 136/143 = 95.1%. The only thing the majority removed is one missed
  gap in 429 answers (Murooj H01 CHK-020 el 17, the element the two reviewers split on). The team decided to go
  back to ONE run and to treat that miss as an error class instead of repeating calls: an approval the documents
  state is still pending (here the employee share plan awaiting the extraordinary general assembly). This replaces
  the earlier majority-of-3 decision and the single-run rule above; it is a design change made after seeing the
  comparison data, so its result is measured again below, not taken from the old runs.
  Change (v11.2): (1) one run per item; (2) guidance for CHK-020 in app/ai/guidance.py that tells the model to look
  for approvals stated to be pending; like the other guidance it names no status. evaluate_test_set now sends
  guidance_for(checklist_id), the backend's text, instead of the copy stored in the test set (identical for every
  existing item, checked 2026-11-09).
  Criteria, written before any v11.2 run: regression on all six sets, ONE run each (the six sets are development
  data for this change): (a) missed gaps = 0 over all keyed elements; (b) status accuracy >= 93% (v11.1 single runs
  gave 93.7-95.1%); (c) Barqan H01 (CHK-020, key Met, no pending approval) stays Met: the guidance must not invent
  a gap. If any fails, the change is not adopted and the result is reported as it is, without tuning on these sets.
  If all pass, the reportable number is the real company hold-out, run ONCE with v11.2 and one run per item:
  pass = 0 missed gaps and accuracy >= 85%.
- v11.2 REGRESSION RESULT (2026-11-14, gpt-6.1-sol, effort medium, ONE run, six sets, 143 cases): (a) missed gaps
  0 over 637 keyed elements: PASS; (b) status 135/143 = 94.4%: PASS; (c) Barqan H01 came out Partially Met, not Met:
  FAILS as written. Murooj H01 (the target miss) is now Partially Met as keyed. The other 7 mismatches are the same
  cases sol always missed (Nibras H05, H20; Rafeef H14, H16, H23; Murooj H05, H23). Invented gaps 30, elements exact
  599/637 = 94.0%, cost $3.15 (about $0.5 per company instead of $1.3 with 3 runs).
  Why (c) failed: the criterion assumed Barqan has no pending approval, without checking the key. The model quoted
  page 50, "Remuneration Policy ... (to be submitted to the General Assembly after conversion)", and noted that
  board-member plan awards still need General Assembly approval: both are in Barqan's documents. The element key
  for H01 el 17, labelled blind by two reviewers on 2026-11-07, already accepts 'covered/partly', so Partially Met
  is an accepted second reading (counted as in Nibras and Murooj). The key is not changed; the prompt is not tuned.
  DECISION (2026-11-14, Maha): v11.2 is adopted with this recorded: (c) failed as written because its premise was
  wrong, shown by the key written before the run. The system runs ONE call per MODEL row (evaluate_requirement,
  not evaluate_requirement_majority) with the CHK-020 guidance. Effect of the guidance on a company with a pending
  approval: CHK-020 becomes Partially Met, the cautious direction (at most 0.5 of 13+ DOCS_GOVERNANCE items, under
  1 point of the overall score); it cannot cause a missed gap. Reportable number: the real company hold-out, run
  ONCE with v11.2, one run per item: pass = 0 missed gaps and accuracy >= 85%.
- Tuning on Munjid stops after v11. Next: the full-company run (step 4), then the hold-out (step 5).
- Result (2026-11-07, effort medium, 3 runs): v10 and v11 both pass (0 missed gaps, majority 92%) and tie on
  invented gaps (29) and stability (22/25). v11 is frozen (git tag prompt-v11-frozen): v10's error (T22, 0/3) is
  systematic (a complete governance manual read as off-topic, which would hit most companies), while v11's
  (T06, 1/3 right) is run-to-run noise in a case the change did not touch. Use --effort medium.
- Open finding: in v11 the re-check searched 217 elements, reported 2 found and accepted 0. At effort medium it
  adds a call per item and changes nothing; decide whether to keep it on the step 4 run, not by more tuning.

Rules:
- Write the stopping rule and the pass criteria down BEFORE a tuning round, not after seeing results.
- One change at a time, each tied to an error class confirmed against the regulation (not to one case).
- When the model and the answer key disagree, judge it against the regulation text (independent reviewers);
  fix the key when the key is wrong, never the prompt to match one case.

## Next step

- Plan the technical architecture (backend, frontend, database, LLM integration, folder structure) before writing any code.

## Git workflow (team rules)

Several people work on this repo at the same time. The goal is that nobody's work is lost and every change reaches `main` through a reviewed Pull Request.

### Starting a task
1. Run `git fetch origin` and `git status`.
2. If there are uncommitted changes you didn't make in this session, stop and ask what to do with them. Never discard them.
3. Create a new branch for the task from the latest `origin/main`. If the task depends on another branch that isn't merged yet, branch from that one and say so.
4. Branch names are short and descriptive, e.g. `profile-questions`, `document-checklist`.

### Committing
- Only commit when the user asks.
- Before committing, run the backend tests, the frontend build, and lint. Don't commit if any fail.
- Show the list of files before committing. Only include files changed for this task.
- Never commit: `.env`, `*.db`, `*.db.bak`, `backend/uploads/`. If a file you didn't touch shows as modified, leave it out and tell the user.

### Syncing with other people's work (before every push)
1. `git fetch origin`.
2. If `origin/<current-branch>` has commits you don't have, merge it: `git merge origin/<current-branch>`.
3. If `origin/main` has commits your branch doesn't have, merge it: `git merge origin/main`.
4. If either merge brought in new commits, run the tests, build, and lint again before pushing. If dependencies changed, run `pip install -r requirements.txt` in `backend/` and `npm install` in `analysis-app/` first.
5. Use merge, not rebase, on any branch that has already been pushed.

### Conflicts
- Never resolve a conflict by just keeping one side. Both sides are someone's work.
- Read both versions and combine them so both changes still work. If you can't tell what one side meant, stop, run `git merge --abort`, and explain the conflict to the user in simple words: which file, what each side changed, and what you suggest.
- After resolving, run the tests, build, and lint before committing the merge.

### Pushing and merging
- Only push when the user asks. Push to a branch with the same name: `git push -u origin <branch>`.
- Never push to `main` directly. Changes reach `main` only through a Pull Request.
- Never merge a Pull Request, force push, `git reset --hard`, or delete a branch unless the user asks for that exact action.
- After pushing, report: the branch name, the commit hash, and any files left uncommitted. If the branch is built on another unmerged branch, say which PR must be merged first.

### Local servers
- Don't stop or restart anything already running on ports 8000 or 5173; those are the developer's own servers. Use other ports for your own tests.
