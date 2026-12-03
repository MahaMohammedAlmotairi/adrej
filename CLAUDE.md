# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository contents

This directory holds source documents for **Adrej: An AI-Powered IPO Readiness Evaluation System**, a CPIT 499 graduation project (Group 5, King Abdulaziz University, Fall 2026, supervised by Dr. Suhair Alshehri). Adrej lets companies build a profile, upload documents, and request an automated readiness evaluation: an LLM analyzes the documents against Capital Market Authority (CMA) regulatory requirements, identifies compliance gaps, generates a readiness score, and produces recommendations.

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
- Older databases (2026-11-26): `add_missing_columns` adds every model column an existing table lacks (not only the
  ADDED_COLUMNS list), as nullable columns. Found when a requirements table made before checklist v6 broke the
  import and GET /document-types ("no such column: requirements.source_article_2026"); tested in test_migrations.
- Run server: `uvicorn app.main:app --reload` (Swagger UI at http://127.0.0.1:8000/docs)
- System test: `python -m scripts.system_test` (`--ai live` for ST-01a with the real model). Black-box over HTTP,
  ST-01..ST-07 mapped to FR1-FR7 / NFR3; criteria written in the script before the first run (2026-11-19).
  The free mode stubs `evaluate_requirement` with Rimaal's answer-key statuses; the expected score is computed in
  the test from the scoring rules below, never with app code. First free run 2026-11-19: PASS, 8/8 scenarios
  (Rimaal 80.9 High; empty market value/float 72.2 Medium). `--ai live` is a check on development data, not the
  report's accuracy number. Shared server set-up for it and `performance_test.py`: `scripts/test_server.py`.
  Policy consent (2026-11-19): every account the scripts create accepts the policy first
  (`test_server.accept_policy`, called in `Harness.sign_up` and for both performance_test accounts). ST-08 (added
  with its criterion before its first run) checks an account that has not accepted: 403 policy_not_accepted on
  upload, PUT /profile and POST /assessments, then the upload works after accepting. Free run 2026-11-19: PASS,
  9/9 scenarios; performance_test --ai off: PASS, 26/26.
  Browser checks (2026-11-27): `python -m scripts.live_run` (test server on 8795, one Rimaal analysis; free by
  default, `--ai live` for real output; since 2026-11-28 also a second, always free analysis) then `python -m scripts.ui_check` (own Vite on 5180, 42 checks in headless
  Chromium: counts, score formula, accordion, filters, PDF download and file name, sidebar desktop/mobile, /settings
  redirect, console errors). Free run 2026-11-27: 42/42; live run the same day (gpt-6.1-sol): 42/42, score 80.9.
  After the old dashboard was restored (2026-11-27): 37 checks (result page score/level/axis bars, report summary
  with Not Met and Insufficient Evidence apart, instead of the new dashboard's charts); free run 37/37. With the
  PDF matching the report page: 39 checks (PDF has the summary and axes with the screen's axis numbers, and no
  dashboard section); free run 39/39. With the consulting-style PDF (2026-11-27): 40 checks (the PDF's sections in
  order after the cover and contents, the screen's score, axis scores and number of findings, the report number,
  no placeholder text); free run 40/40.
  Gap cards and recommendation filters (2026-11-28): 55 checks (each gap in a Card as on the recommendations page;
  recommendations: one card each, the three filters alone and combined, the count, the no-match message, clear
  filters; expected values from the API). Then 58 (2026-11-28): live_run also makes a second analysis, always free
  (market value and public float empty, as ST-01b: 72.2 Medium), and ui_check sets the filters on both pages,
  switches to it with the selector and checks every filter is back at «الكل» with its full count (11 gaps, 11
  recommendations vs 9 and 9). Free run 58/58; pytest 236 passed; check:contrast 180/180.
  Then 61 (2026-12-01): the report in English (see "Report in both languages"); free run 61/61.
  Dummy OpenAI client (2026-12-01): system_test's DummyClient (also used by live_run) refuses every call with a real
  openai.APIConnectionError, not a RuntimeError: after df3efe8 (#54) only OpenAI errors and the translation errors
  are caught, so a RuntimeError failed every assessment (system_test 3/9, live_run failed). Test code only, no app
  change. After the fix: system_test free PASS 9/9; performance_test --ai off PASS 26/26; ui_check 61/61.
  Encryption at rest (2026-11-19): pytest and test_server.py use a fresh random FILE_ENCRYPTION_KEY, never the one
  in .env. After the change: pytest 199 passed (12 new in tests/test_crypto.py); system_test free PASS 9/9;
  performance_test --ai off PASS 26/26.

## Git conventions

- Do NOT add `Co-Authored-By` trailers or any AI/Claude attribution to commit messages or PR descriptions. This is also enforced in `.claude/settings.json` (`attribution.commit` / `attribution.pr` set to empty).
- Every commit Claude makes for Maha is authored and committed as her: `Maha Almotairi <m.almohammed256@gmail.com>`,
  never as "Claude" or any other name. Set it in the repo (`git config user.name` / `user.email`), not per command.
- The same holds for every teammate: commits Claude makes for Raghad (or anyone else) are authored and committed as
  that person, with the email of their GitHub account, and PR descriptions carry no "Generated by Claude Code" line.
- Commits are NOT signed (`git config commit.gpgsign false`): a signature from a tool's own key is not linked to
  her GitHub account and shows "Unverified". Her own unsigned commits show no badge; Claude's must look the same.
- Past commits are not rewritten to fix authorship or signatures (no rebase, amend of pushed commits or force push).

## Documentation rule

- Every change to behaviour, an interface or a decision updates, in the same commit, the README that describes it
  (`backend/app/ai/README.md` for the AI module, `README.md` for setup and structure) and the matching CLAUDE.md
  section. A README that still describes the old behaviour is a bug.

## Security measures (record for the report's Security section)

- 2026-11-17: the Arabic translation calls (app/ai/arabic.py, scripts) are also sent with `store=False`.
- 2026-11-17: every OpenAI call is sent with `store=False` (app/ai/evaluator.py, tested): OpenAI keeps no copy of
  company documents or answers as application state. API data is not used for training by default; abuse-monitoring
  logs are kept up to 30 days (OpenAI "Your data" page). Zero data retention needs OpenAI's approval: not requested.
- API keys live only in `backend/.env`, which is never committed; keys are never shared in chat or screenshots.
- 2026-11-19: encryption at rest (branch feature/encryption-at-rest). `app/services/crypto.py` is the only module
  that uses the key: Fernet (cryptography library), key in FILE_ENCRYPTION_KEY (backend/.env, each teammate their
  own, never shared; the server refuses to start without a valid one and never prints it). Encrypted: uploaded PDFs
  (`.pdf.enc`; text extracted in memory, no decrypted copy on disk) and the DB columns with document content or
  model text about it (documents.extracted_text, document_pages.text, assessment_results.evidence/gap/
  recommendation/gap_ar/recommendation_ar, assessment_elements.quote/note/note_ar), via the EncryptedText column
  type (still TEXT). Older plaintext data is encrypted at start-up (idempotent). Decryption failure -> 500
  decryption_failed, server keeps running; delete never decrypts. Not encrypted (known limitation): original_name,
  company name and profile answers, user emails. One key for all data; losing it loses the data; future work:
  envelope encryption. Text is still sent decrypted to OpenAI during analysis (store=False). No HTTPS (localhost).
  Old data check (2026-11-26): a database and uploads made with the pre-encryption code (origin/main f51f624), then
  the branch started in the same folder with a key (port 8791): first start encrypted 131 values and 1 file; the
  old document, its pages and the old assessment (gaps, gap_ar, quotes, notes) read back equal to the originals;
  the file decrypts to the original bytes; a second start encrypts nothing. With another key: pages and document
  list give 500 decryption_failed, delete works (204, file removed), server keeps running. GET /assessments/{id}
  with another key gave a bare 500 (Pydantic wrapped the DecryptionError in a ResponseValidationError while the
  results loaded lazily). FIXED 2026-11-26: the route loads the results and elements itself, after the ownership
  check (another company still gets 404), so it gives the same 500 decryption_failed; tested with a wrong key in
  tests/test_crypto.py. GET /assessments has no encrypted field; POST returns an assessment with no results yet.
- 2026-11-26: email OTP delivery. Codes never arrived because backend/.env had EMAIL_BACKEND=console (codes only
  written to the log while the API answered 201); an unset EMAIL_BACKEND also fell back to console silently. Now
  EMAIL_BACKEND has no default: app.services.email_sender.check_email_settings() runs at start-up and stops the server
  if it is unset or unknown, or if it is smtp with an empty SMTP_HOST/USER/PASSWORD/FROM (names only, never
  values); console logs a warning at every start. Port 465 uses SMTP_SSL, other ports STARTTLS. A failed send is
  502 email_send_failed (unchanged) and logs the error type and SMTP reply code, never the code, recipient or
  password. Gmail needs an App Password. Tests: tests/test_email_sender.py (fake smtplib, no real email).
- 2026-11-27: only the latest OTP code is valid (app/services/otp.py). Already before: a resend replaces the code
  hash on the same challenge row and a new login/register/reset deletes every open challenge of the user (all
  purposes), so an old code was refused in normal use. Gap found and fixed: two overlapping resends both passed the
  cooldown check and both emailed a code, only the last saved one valid (send_count also lost a send), and a verify
  that read the old hash just before a resend could still consume the challenge. Now resend is one conditional
  UPDATE (WHERE send_count = the value read): the second overlapping resend gets resend_too_soon and sends nothing;
  the consume UPDATE also requires the code hash that was checked (a replaced code -> invalid_code, no attempt
  spent). Old codes are overwritten (no hash kept), not marked: no new column or migration. Expiry (10 min),
  cooldown (60 s), attempts and send limit unchanged; codes are never logged. Tests in tests/test_auth_otp.py (the
  two race tests fail on the old code).
- 2026-12-01: document errors (branch specific-exception). `backend/app/errors/documents.py`: DocumentError
  (code, status_code, message, optional file_name and extras) and one handler in app/main.py giving the project's
  shape {"detail": {"code", "message", ...}} (as auth_error; services/auth.py not changed). Codes:
  document_type_not_allowed 422, too_many_files 400, file_too_large 413, empty_file 422 (was 400),
  unsupported_file_type 415 (was 400), password_protected_file 422 (new: doc.needs_pass; was a generic 400),
  corrupted_file 422 (was 400 with PyMuPDF's message in the text; only pymupdf.FileDataError and
  pymupdf.mupdf.FzErrorBase are caught, as in Raghad's narrowed except: any other exception is a bug, not hidden),
  document_not_found 404 (also another company's
  document, same body), document_storage_failed 500 (OSError on save; was a bare 500). Before, the document routes
  answered a plain-text detail, which the frontend showed as "unknown". Messages and logs never hold document text,
  paths, the stored uuid name or a library message (only the exception type is logged); file_name is the user's
  original name, shown by the frontend (strings.common.fileError). Upload stays all or nothing. Delete: rows first,
  then the file; an OSError on the file is logged (document id + type) and the delete still answers 204. Upload
  rollback: an OSError removing an already stored file is logged (its position in the upload + type: no document id
  exists before the commit) and the ORIGINAL error is raised (before, the clean-up error replaced it). Scanned
  PDFs are still accepted with the warning (no NoExtractableTextError). Unchanged: DecryptionError /
  decryption_failed, storage.load_pdf, get_company_or_404 (its 404 stays a plain string). Tests in
  tests/test_document_upload.py and tests/test_extractor.py (PDFs built in the test, no binary fixtures).
  Global handler (2026-12-01, on specific-exceptions): any exception no other handler answers gives 500
  internal_error in the same shape (app/main.py), never the exception's text; logged as the exception type and the
  route only (Starlette re-raises it after the response, so the server's log keeps the traceback). Before, a bare
  "Internal Server Error" text the frontend showed as unexpected_response. Tested with an exception from outside
  PyMuPDF during an upload: JSON 500, nothing private in the body, and no file or row kept.
- The real company's files: confidential, seen by Maha only, personal data redacted before any upload, never
  committed to GitHub, deleted from the system after the evaluation; processed only by the system model
  (gpt-6.1-sol), never by a model with longer retention (claude-fable-5-2 requires 30-day retention).
- Backend routes under /companies/{company_id}/ require the signed-in user's own company (2026-11-09).
- 2026-11-26: POST /companies removed. It created a company without a session (found by Dhuha in PR #22) and
  nothing used it: a company is created only by POST /auth/register, together with its first user (tested).
- 2026-11-19: terms of use and privacy policy consent. Shown after login and required before any use of the app;
  the backend refuses POST /companies/{id}/documents, POST /assessments and PUT /profile (403 policy_not_accepted)
  until the CURRENT_POLICY_VERSION in app/policy.py is accepted. GETs and deleting documents stay open, so a user
  who has not accepted a new version can still delete their data. Every acceptance is kept in policy_acceptances
  (user_id, policy_version, accepted_at), never changed, to show which version was accepted before files were sent
  to OpenAI. The client sends back the version the backend gave it; another version is refused (409). A new version
  asks every user again. The text (strings.policy in the frontend) states only what the code does; open TODOs, not
  yet decided: retention period, data deletion, hosting location, privacy contact, the OpenAI policy link.
- 2026-11-28: policy v2026-11-28 (branch profile-policy-view). New text written by the team in both languages (10
  sections, numbered items rendered as ordered lists, OpenAI link at the end of section 3), so CURRENT_POLICY_VERSION
  became "2026-11-28" and every user accepts again. Rule (TODO(policy-english) resolved): the Arabic (strings.ts) and
  English (strings.en.ts) texts say the same thing and share one version; a change to either needs a new version.
  Each acceptance records its language: policy_acceptances.language ("ar"/"en", the interface language the text was
  shown in, sent by the client, any other value 422; NULL for rows saved before, added by add_missing_columns), in
  /auth/me as policy_accepted_language. The profile page shows the acceptance date, version and language and a
  read-only view (PolicyViewModal, closable; the consent modal stays not dismissible). Shared text component:
  PolicyContent. Tests in tests/test_policy_consent.py; ST-08 also checks the language. Checked against the code
  before the commit, three points were reworded in the same version (password: one-way hash; encrypted: the files,
  their text and the model's texts in the results; sharing also names the email service provider).

## Scope (narrowed)

- Target: Limited Liability Companies (LLC) preparing for IPO
- Market: Main Market only (Nomu / Parallel Market excluded from this phase)
- Regulatory scope: ROSCO Part 1, Part 4, and Part 7 only (Continuing Obligations kept)
- IPO readiness checklist narrowed from 420 to 291 atomic items after scoping

## Key design decisions

- The "issuer must be a joint stock company" condition is a mandatory first-step prerequisite shown to every LLC applicant. It is NOT scored as a normal pass/fail checklist item.
- No AI module for the LLC-to-JSC legal conversion (it falls under Saudi Companies Law via the Ministry of Commerce, not CMA/ROSCO). Instead: a static informational page, and it will be listed as Future Work in the report.
- No vector database. Filtering requirements by market type uses plain SQL, not semantic search.
- The IPO readiness questions are step 1 of a new analysis (questions -> upload documents -> analysis), no longer on
  the profile page (2026-11-19). The answers are still saved on the company (PUT /profile), where the rule engine
  reads them (applies_if, profile_field) when an assessment runs; each new analysis shows them pre-filled. A saved
  assessment never rereads them (its results store the statuses), but it also does not keep a copy of the answers
  it was run with: if they change later, an old report cannot show them.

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
- Score shown as stored (2026-12-01, Dhuha; replaces the whole-number rounding of PR #53, closed unmerged): the
  overall and axis scores keep the one decimal scoring.py stores and are never rounded for display. One format
  everywhere: at most one decimal, no trailing ".0" (80.9 -> "80.9%", 81.0 -> "81%"): formatPercent (frontend: result
  page, history list, report page) and report.format_number (summary and PDF, via report_pdf.number). Before, only
  formatPercent rounded (to a whole number, with the Arabic sign ٪); now every page uses "%". The level is read from
  the same stored value (scoring.py: `level = "Low" if capped else level_for(overall)`), so 79.6 shows 79.6%, Medium.
- Critical items: if CHK-047 (operating history), CHK-048 (3 years of audited financial statements), or CHK-052 (working capital) is Not Met or Insufficient Evidence, the overall level is capped at Low regardless of the percentage (Insufficient Evidence added 2026-11-09, Maha: no proof of a mandatory condition cannot be Medium). The message names the reason: not met, or no evidence found (check the right document was uploaded). Partially Met does not cap.
- SUPERSEDED 2026-11-14 by the single run decision (v11.2, one call per MODEL row; see below). Was: every MODEL row is evaluated 3 times and the majority status is kept, a tie going to the more cautious status (decided 2026-11-09, Maha): the test sets are scored the same way, so the delivered system is the measured one. `evaluate_requirement_majority()` in app/ai/majority.py; the test runner uses the same `majority_status()`. On the clean hold-outs a single run gave 196/213 = 92% and 1 missed gap; the majority 66/71 = 93% and 0. Cost about 3x (about USD 1.3 per company with gpt-6.1-sol).

### Document classification

- On upload, the user selects the document type from a dropdown using the evidence_document values (excluding "none").
- Only pre-advisor documents can be uploaded (2026-11-19): a type is offered by GET /document-types and accepted by
  the upload only when at least one scored requirement (MODEL/DOC/CODE) uses it as evidence_document
  (`get_allowed_document_types`, the one list). The after-advisor types (advisor_documents, prospectus,
  underwriting_agreements) are evidence only of INFO rows, so they are not listed and their upload gets 422 like any
  unknown type. That stage stays in the report as next steps, read from the WITH_ADVISORS requirements, not from
  uploads. The checklist, the requirements rows and the scoring are unchanged.
- Automatic document classification by AI is listed as Future Work.

### Readiness report (backend side)

- PDF on the server (2026-11-27, decided with Dhuha): GET /assessments/{id}/report.pdf, Playwright (headless
  Chromium) prints HTML built from the saved assessment (app/services/report_pdf.py). Chosen over WeasyPrint because
  the team works on Windows (WeasyPrint needs the GTK/Pango runtime there; Playwright needs only
  `playwright install chromium`). Owner only (404), completed only (409 report_not_ready), 503
  report_engine_unavailable without Chromium or without the playwright package (2026-11-27: Dhuha's venv had no
  playwright, so the lazy import raised ModuleNotFoundError, a bare 500 the client showed as "unknown"; fixed by
  pip install -r requirements.txt, and an ImportError is now the same 503). In memory only (no file, Cache-Control: no-store), nothing of the
  content logged, JavaScript off and network blocked in Chromium. Font embedded from app/assets/fonts. The print
  button (window.print) is gone. No html2canvas/html2pdf. Known limit: PyMuPDF and PDFium (Chrome's viewer) misorder
  letters inside some Arabic joined pairs when extracting or searching; WeasyPrint measured worse (1/7 vs 4/7 words).
- Gaps and recommendations pages (2026-11-28, Dhuha, UI only): every gap is a Card like the recommendations. The
  recommendations page has the gaps page's filters (severity, axis, status) and count, one shared filter bar and hook
  (pages/results/ResultFilters.tsx, useResultFilters.ts). A recommendation's severity, axis and status are those of
  the result it is built from (same checklist_id, frontend mapping only; no backend change). Filters reset when
  another analysis is chosen.
- Short titles (st1, 2026-11-27, Dhuha chose this over a prompt change): written ONCE per requirement by
  scripts/build_short_titles.py into data/short_titles.json (LLM + code checks, 34/34 passed), stored on each
  result when the assessment runs (assessment_results.short_title_ar), API field short_title. Fallback: a missing
  stored title (older assessments) uses data/short_titles.json, then the first 8 words of the regulation text + "…". The evaluation prompt, its schema, PROMPT_VERSION and the Arabic
  step are unchanged, so no regression run is needed; Maha owns the model part and this does not touch it.
- Old design restored (2026-11-27, Dhuha): النتيجة and the analysis page show the score, level and axis bars; the
  report page opens with «الملخص التنفيذي» (score circle, level, the summary text of app/services/report.py, four
  counts) and «تقييم محاور الجاهزية». The new dashboard (score formula, status bar, heatmap, gaps by severity, first
  3 gaps) is removed, with its code (ReadinessDashboard, report_pdf.dashboard). dashboard.ts keeps only the gaps-list
  ordering. Not Met and Insufficient Evidence are never merged.
- Server PDF redesigned (2026-11-27, Dhuha), after a consulting-style design reference (a mock-up: its placeholders,
  generic actions, merged statuses and mixed scoring table were not copied). Sections: cover, contents, executive
  summary, scope and methodology, results, detailed findings, roadmap, appendix A (every requirement), appendix B
  (documents), disclaimer; the report page on screen is unchanged. Every number from the saved assessment; points,
  thresholds and the cap read from scoring.py. Fixed rules, no model call: strengths = the highest axis, the Met
  critical items, the Met CODE thresholds; highlights = the high-severity gaps; general recommendation = a template
  chosen by capped / high / medium / none, plus the lowest axis; roadmap = high, then medium, then the WITH_ADVISORS
  steps (one table: the checklist's category column is too coarse to group them). Findings: each article not met
  with verdict, note_ar and verified quote; covered articles with a verified quote; recommendation_ar, else English.
  Footer by CSS @page margin boxes (embedded font).
- Known limits of the report:
  - MODEL recommendations are shown (PDF findings and the recommendations page) as the generic Arabic sentence of
    app/ai/arabic.py (arabic_recommendation: «يُرجى تعديل المستندات أو استكمالها بما يحقق متطلبات: المادة …»), because
    only the English model recommendation (`recommendation`) is specific. Kept as it is for now (decided 2026-11-27,
    Dhuha); translating the model's recommendation in the Arabic step is planned with Maha (her AI module: it needs
    criteria written first and a run, like ar1).

- Report in both languages (2026-12-01, Maha): the report, on screen and the PDF, follows the interface language.
  GET /assessments/{id}/report.pdf?lang=ar|en (default ar, other values 422; the client sends the interface
  language). Arabic: the Arabic texts of the results (title_ar, gap_ar, note_ar, recommendation_ar, short titles), as
  before, unchanged. English: the English the evaluation wrote (title, gap, note, recommendation, which is specific,
  unlike the generic Arabic recommendation sentence) and the backend's status names, left to right; file name
  Readiness-Report-<company>-<date>.pdf. Every fixed text of report_pdf.py and ReportPage.tsx is written in both
  languages side by side, t("عربي", "English"); numbers, rules and layout are the same. GET /assessments/{id} also
  returns summary_en (app/services/report.py, the same sentences as the Arabic summary). English short titles are
  the first 8 words of the English title (no English short titles exist); in the PDF's lists they carry the code too,
  because CHK-047 and CHK-048 start with the same 8 words. Display only: no change to the evaluation, scores,
  statuses or the Arabic. Checks: pytest (4 new tests in test_report_pdf.py), ui_check 61/61 (3 new English checks:
  report left to right with the English heading and summary_en, same score, English PDF file name, headings and
  score).
- The report's summary is written by code from the saved results (`app/services/report.py`, Arabic), never by the
  model, so it always matches the scores. It names the critical item that caps the level and why. It counts Not Met
  and Insufficient Evidence as two numbers (2026-11-27; before, one number for both).
- Each assessment keeps the list of documents it was run on (`assessment_documents`), because starting a new
  analysis replaces the company's documents.
- `GET /assessments/{id}` returns the `WITH_ADVISORS` rows as `next_steps` (the roadmap), never scored. Each next
  step has `title_ar` from data/arabic_texts.json (ar1.2), or null when not translated (then show `title`).
- Arabic output in the backend (2026-11-18): each result also has `title_ar` and `status_ar` (read from
  `app/ai/arabic.py`, not stored), `gap_ar`, `recommendation_ar` and `arabic_version` (stored), and each element
  `note_ar` (stored), next to the English, which is never changed. MODEL items get them from `arabic_result()`
  after the evaluation (one more call per item with gaps); DOC and CODE items from Arabic texts in the rule engine
  (LR-01/02 default texts checked with `check_translation`). Assessments saved before have null Arabic gaps: show
  the English. The summary uses the same status names (`STATUS_AR`), e.g. «لا توجد أدلة كافية».
- Each element in GET /assessments/{id} also has text_ar (the official Arabic paragraph, from
  data/arabic_texts.json, not stored), shown in the gaps list next to the verdict, note and evidence.
- Arabic output in the frontend (2026-11-19): the gaps and recommendations pages and the report (screen and print)
  show `title_ar`, `gap_ar` (or `status_ar` when there is no gap text) and `recommendation_ar`; the English is kept
  in the types and shown only when the Arabic is missing (assessments saved before ar1). Every text that can be
  English (fallbacks, references, company and file names) has `dir="auto"`. The report uses "IBM Plex Sans Arabic"
  first (Tahoma/Arial have no Arabic glyphs on Linux). Display only: no change to scores, statuses or the English.
- Interface languages and themes (2026-11-27, branch feature/i18n-dark-mode, UI only): Arabic (default) and English,
  light and dark (default: prefers-color-scheme), kept in localStorage (adrej.language, adrej.theme) and applied
  before the first paint by index.html. Texts: `ar` in analysis-app/src/config/strings.ts, `en` in strings.en.ts
  (same keys, a build error otherwise); `strings` is a lazy Proxy that reads the current language when a key is
  read, and LanguageRoot re-renders the tree without remounting (option b, chosen over useI18n() in ~41 files to
  limit merge conflicts). Rules: (1) never copy a string from `strings` into state, a module constant computed once
  or stored data; read it at render time or use a getter (`npm run check:i18n` fails otherwise); (2) the switch
  relies on the whole tree re-rendering, so adding React.memo or enabling the React Compiler requires revisiting
  the i18n approach first. In English the results show the API's English (pickText); document type names and short
  titles have no English from the API (strings.documentTypes; first 8 words of the English title + "…"). The
  on-screen report follows the interface language since 2026-12-01 (see "Report in both languages" below), and
  follows the theme (2026-11-27: --report-* variables in report.css, light = the original colours, dark only in
  @media screen, print always light); the downloaded PDF (own CSS in report_pdf.py) is always light, a line under
  the download button says so. Report dates use LOCALES.ar (Gregorian, Latin digits). Eight light report text
  colours below 4.5:1 were darkened minimally (same hue); the PDF keeps its own colours (not changed here). English status names are the backend's (Met, Partially Met, Not Met, Insufficient
  Evidence). Regulatory English from data/arabic_glossary.json; terms not in it are listed for review in
  analysis-app/README.md. TODO(policy-english) resolved 2026-11-28: both policy texts share one
  CURRENT_POLICY_VERSION and each acceptance records its language (see Security measures). Contrast: `npm run check:contrast` checks every pair in both themes,
  no exemptions, exit code 1 on any failure; success/warning/danger were darkened in light (#166534/#92400e/
  #b91c1c) so plain text and text on their tint pass 4.5:1; status-pill text has its own tokens. Dark elevation
  (2026-11-27): page darkest, then header (own tokens header / header-border), cards and the navy sidebar (inner
  edge: 1px inset shadow in sidebar-edge); light values of the new tokens are the old ones, light unchanged.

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
- ARABIC OUTPUT (ar1): criteria written 2026-11-17 BEFORE any translation run (Maha: Arabic output now, not Future
  Work; the English 2026 text stays the source of truth; the model must use the official CMA wording, not its own).
  Design: the evaluation is unchanged (v11.2, English); app/ai/arabic.py adds Arabic AFTER it and never changes a
  verdict, status or English text. Official terms: data/arabic_glossary.json, 81 terms, each found in the CMA's
  official Arabic texts (Glossary of Defined Terms 2026, ROSCO 2024, Corporate Governance Regulations, Listing Rules
  2026, read by OCR because their PDF text layer reverses joined letters). Wording reference: the official Arabic
  article of each item (data/arabic_reference.json). Fixed texts (34 titles, 117 regulation paragraphs) are
  translated once by scripts/build_arabic_texts.py into data/arabic_texts.json; the model's notes are translated
  per company (translate_notes, store=False). check_translation() rejects any text that drops or changes a number
  or does not use the official term; a rejected text is shown in English.
  Pass criteria: (1) tests show the Arabic step never changes the evaluation and survives API errors; (2) fixed
  texts: >= 95% pass the checks (the rest stay English and are listed); (3) notes of every gap element in the v11.2
  six-set runs (scripts/check_arabic_notes.py): >= 90% pass; (4) Maha reads 20 random fixed texts and 20 notes
  against the official wording; a wrong term is fixed in the glossary (never a prompt change for one case).
- ARABIC OUTPUT RESULT (2026-11-18, gpt-6.1-sol, run by Maha): (1) PASS, tests. (2) fixed texts 151/151 = 100% pass the
  checks (34 titles, 117 paragraphs; data/arabic_texts.json). (3) notes 258/260 = 99.2% (a first run lost the
  connection on every call and was rerun; the script now retries). The 2 rejected stay English as designed:
  "external auditors" not given its official term (مراجع الحسابات), and one long CHK-020 note. Seen while checking,
  to fix after the review: the POL-02 title carries the internal text "parent_check = POL-02" (in the English too);
  paragraph references inside regulation text keep Latin letters ("الفقرة (a)") instead of the official (أ); the
  CG-02 title reads "العضو المستقل" where the plural fits. (4) pending: Maha's review of 20 fixed texts + 20 notes.
- ARABIC REVIEW WAIVED (2026-11-19, Maha): criterion (4), the human review of 40 samples, is dropped. The Arabic
  rests on the code checks of (2) and (3) only; the report must not say the translations were reviewed by a person.
  Fixes applied (ar1.1), display text only, all 151 texts still pass the checks: POL-01/02/03 Arabic titles no longer
  carry "parent_check = POL-0x"; Latin paragraph letters in the Arabic regulation text are the official Arabic
  letters ((a) -> (أ), (b) -> (ب) ...); CG-02 title "الأعضاء المستقلون" (glossary accepts this form). The ENGLISH
  POL titles still carry "parent_check": they are left as they are because the title is part of the model's input
  (build_user_message), so changing it is a system change that needs a regression run first.
  check_translation now ignores internal item codes (POL-01, CHK-020) when it compares numbers.
- ARABIC NEXT STEPS (ar1.2, issue #24): criteria written 2026-11-26 BEFORE any run. The report's 21 next steps
  (WITH_ADVISORS rows) had no Arabic title: build_arabic_texts skipped them. Same method as the 151 ar1 texts:
  `python -m scripts.build_arabic_texts --next-steps` translates only those 21 titles (same prompt, glossary,
  check_translation, up to 3 attempts, gpt-6.1-sol medium, store=False) and MERGES them into
  data/arabic_texts.json; it never resends or changes the 151 accepted texts (it stops before writing if one would
  change). Wording reference added to data/arabic_reference.json from the same OCR as ar1: ROSCO (2024) Articles 38,
  39, 40, 44 and 46 (the full Article 46 for its 16 rows) and Listing Rules Article 17 (LR-05). These are the 2024
  numbers, used because the official Arabic OCR is the 2024 edition; in ROSCO 2026 the same articles are 20, 21, 22,
  24 and 26 (column source_article_2026, same text). The 2026 English stays the source of truth. Pass: at least 20 of 21 titles pass check_translation; a failed title stays English and
  is listed here. If fewer than 20 pass, the result is reported as it is, with no prompt change for these rows.
  Expected cost about USD 0.45 (about 60,000 input and 30,000 output tokens), at most about USD 1.35 with 3
  attempts each. Backend: NextStepOut.title_ar (Requirement.title_ar -> item_title_ar), null until translated, so
  the frontend shows the English. ARABIC_VERSION is ar1.2. Display only: no change to scores, statuses or next_steps.
  RESULT (2026-11-26, run once by Maha, gpt-6.1-sol, medium): PASS, 21/21 titles pass check_translation, none left
  in English. Checked after the run: the 151 ar1/ar1.1 texts are byte-for-byte unchanged (34 + 117), file version
  ar1.2, 55 titles in all. Display fix after the run, as in ar1.1 (both still pass the checks): CHK-088 and CHK-089
  "(9)(a)" / "(10)(a)" written with the official Arabic letter, "(9)(أ)" / "(10)(أ)". The script prints no cost.
- Tuning on Munjid stops after v11. Next: the full-company run (step 4), then the hold-out (step 5).
- Result (2026-11-07, effort medium, 3 runs): v10 and v11 both pass (0 missed gaps, majority 92%) and tie on
  invented gaps (29) and stability (22/25). v11 is frozen (git tag prompt-v11-frozen): v10's error (T22, 0/3) is
  systematic (a complete governance manual read as off-topic, which would hit most companies), while v11's
  (T06, 1/3 right) is run-to-run noise in a case the change did not touch. Use --effort medium.
- RE-CHECK KEPT (decided 2026-11-19, Maha; closes the v11 open finding, which was measured with gpt-6-luna). With
  gpt-6.1-sol the re-check does change verdicts, and almost always correctly: v11.2 six sets (1 run) 216 elements
  searched again, 6 changed to covered, 5 right by the key, 1 not (Rafeef H12 72(b), key not_applicable/violated;
  the item status was still right); v11.1 sol runs (3 runs) 698 searched, 14 changed, 14 right. It removes invented
  gaps, it runs only on items with a missing/partly/not_shown element (56 of 143), and every reported number and cost
  already includes it; removing it would be an unmeasured system change.
- HOLD-OUT 6 (third ARABIC company, synthetic group with subsidiaries and a recent material restructuring, so
  CHK-050 applies; asked for by Maha 2026-11-21): criteria written 2026-11-22 BEFORE the company exists. Built like
  hold-out 5: documents written by an agent that never saw the prompt, code, test sets or results; element key
  labelled blind by two reviewers, disagreements settled by two arbiters against the regulation text. Run ONCE with
  the current system: v11.2, gpt-6.1-sol, effort medium, ONE run per MODEL row (as the backend runs it):
  `python -m scripts.evaluate_test_set --pdf data/tests/holdout6/Holdout_data_room.pdf --test-set data/tests/holdout6_test_set.json --repeat 1 --effort medium`
  Pass = 0 missed gaps over all keyed elements AND status accuracy >= 85% (accepted second readings counted as in
  hold-outs 2-5). Arabic output (ar1.1, read from data/arabic_texts.json, notes by translate_notes): every Arabic text
  shown passes check_translation (a failed one stays English, as designed); reported as a count, no pass bar. No change
  to the prompt, guidance or checks based on its result; if one is made anyway, this set becomes development data.
  It does not replace the real company hold-out as the reportable number.
- HOLD-OUT 6 RESULT (Madarij Al-Ma'rifa, Arabic education group; run ONCE by Rifal 2026-11-26 17:11, the first and
  only run, v11.2, gpt-6.1-sol, effort medium, 1 run): FAIL on the 85% criterion. Status 19/23 = 83% (none of the 4
  misses is an accepted second reading: no model verdict is in the key's accept list); missed gaps 0 over 113 keyed
  elements: PASS; elements exact 100/113 = 88%, gap/no-gap right 104/113 = 92%, invented gaps 9; quote check
  overruled the model 0 times; cost $0.61. Arabic (ar1.2 file): fixed texts shown 89/89, gap notes 66/66 pass
  check_translation. The 4 misses, all stricter than the key or the same points: H04 CHK-048 Met -> Partially Met
  (the model counts the three years from the stated application date, 15 Jan 2027, and asks for FY2026; the key
  counts the three audited years held now); H05 CHK-049 Partially Met -> Not Met (the September 2026 interim review
  is stated to be in progress; the model reads it as a breach, the key as a part not yet shown; same row and
  direction as Nibras H05 and Murooj H05, where the key also accepted Not Met); H11 POL-02 Not Met -> Insufficient
  Evidence (the disclosure policy says the insider policy is separate and not yet approved; the model says not
  shown, the key violated; both 0 points); H13 LR-04 Met -> Partially Met: the MODEL answered 6(b) not_applicable,
  an accepted reading, and the SCOPE CHECK changed it to not_shown, because 6(b) ("Any restriction on transferability
  ... must be approved") has none of the condition words. Without that code change the case is Met (20/23 = 87%).
  Recorded as it is; the key is not changed. Hold-out 6 is development data from now on.
- v11.3 (two changes, each tied to an error class confirmed on recorded runs): criteria written 2026-11-26 BEFORE
  any code change or run (Maha agreed).
  (A) Guidance for CHK-049 (app/ai/guidance.py): interim statements whose auditor review the pages say is still in
  progress are a part not yet shown, not a breach; figures stated to be neither audited nor reviewed still break it.
  Like all guidance it names no status. Error class: a review stated to be in progress read as a breach (Nibras H05,
  Murooj H05, Madarij H05; the keys say partly).
  (B) Scope check (app/ai/elements.py): an element whose text starts with "Any <thing> ... must" applies only if such
  a thing exists, so it counts as conditional and not_applicable is accepted for it. Policy rows (POL-*) are
  unchanged (scope words only). Error class: a condition stated as "Any X must" (LR-04 6(b); no other scored
  element starts with "Any").
  Pass criteria, all required: (1) offline replay of (B) on every recorded element CSV (no API): only elements whose
  model verdict is not_applicable and whose text starts with "Any" may change, and no change creates a missed gap
  against the key. (2) ONE run of v11.3 on the seven sets (Munjid, Barqan, Rimaal, Nibras, Rafeef, Murooj, Madarij,
  all development data): missed gaps 0 over all keyed elements; status on the six older sets not below v11.2's
  135/143; every CHK-049 case keyed Not Met (Munjid T03, Barqan H05, Rimaal H05, Rafeef H05) stays Not Met (the
  guidance must not soften a real breach). (3) If any criterion fails, v11.3 is not adopted, the system stays v11.2,
  and the result is reported as it is, with no tuning on these sets. (4) The reportable number then comes from a
  NEW hold-out 7, built like hold-out 6 and run ONCE with v11.3: pass = 0 missed gaps and status >= 85%.
- v11.3 RESULT (2026-11-26, gpt-6.1-sol, effort medium, ONE run, seven sets, run by Maha): criteria MET.
  (1) Offline replay of (B) on every recorded element CSV available here (sol v11/v11.1 x3 on the six sets, the
  hold-out 6 v11.2 run, the luna runs): 38 not_applicable verdicts, 1 changed (Madarij H13 LR-04 6(b), key
  not_applicable/covered), 0 changed without "Any", 0 new missed gaps. The v11.2 x1 six-set CSVs, replayed by Maha
  on her machine: 6 not_applicable verdicts, 0 changed, 0 new missed gaps.
  (2) Missed gaps 0 over 750 keyed elements: PASS. Six older sets 135/143 = 94.4% (Munjid 25/25, Barqan 24/25,
  Nibras 20/22, Rimaal 23/23, Rafeef 20/23, Murooj 23/25), equal to v11.2: PASS. CHK-049 keyed Not Met stay Not Met
  (Munjid T03, Barqan H05, Rimaal H05, Rafeef H05): PASS. The six-set misses are the same 8 cases as v11.2 (Barqan
  H01; Nibras H05, H20; Rafeef H14, H16, H23; Murooj H05, H23). Madarij (development data now) 21/23 = 91%: H05
  and H13 now as keyed; H04 and H11 unchanged. Effect of (A): Madarij H05 Partially Met as keyed; Nibras H05 and
  Murooj H05 still Not Met (accepted second readings in their keys), so the guidance fixed 1 of the 3 cases it
  targeted. Invented gaps 27 on the six sets (v11.2: 30), 6 on Madarij. Cost $3.75 for 166 cases.
  DECISION (rules written before the run): v11.3 is adopted. The reportable number comes from hold-out 7.
- HOLD-OUT 7 (fourth ARABIC company; standalone LLC with no subsidiaries and an employee share plan, so
  CHK-205/206/207 apply; chosen by Maha 2026-11-26): criteria written 2026-11-26 BEFORE the company exists. Built like
  hold-out 6: documents written by an agent in an isolated folder that sees only the writer spec and the verbatim
  requirements, never the prompt, guidance, code, test sets, keys or results; element key labelled blind by two
  reviewers, disagreements settled by two arbiters against the regulation text; the writer's notes are sealed from
  the reviewers. Run ONCE with v11.3, gpt-6.1-sol, effort medium, ONE run per MODEL row:
  `python -m scripts.evaluate_test_set --pdf data/tests/holdout7/Holdout_data_room.pdf --test-set data/tests/holdout7_test_set.json --repeat 1 --effort medium`
  Pass = 0 missed gaps over all keyed elements AND status accuracy >= 85% (accepted second readings counted as in
  hold-outs 2-6). Its result is the reportable number for v11.3, reported as it is; no change to the prompt, guidance
  or checks based on it (if one is made anyway, it becomes development data).
  Key ready (2026-11-26): Wiqaa Packaging Industries, 48 pages, 25 cases (12 Met, 7 Partially Met, 6 Not Met), 116
  elements; the two blind reviewers agreed on 113, the 3 others (H12 POL-01 65(a)(15) and (16), affiliates left out;
  H14 POL-03 72(b), the employee share plan portfolio) settled by two arbiters: partly, partly, missing, the other
  reading also accepted. Checked against the writer's sealed notes AFTER the key was final: 24/25 case statuses
  match; H24 CG-09 (writer: Met, key: Partially Met, Met accepted) because the whistleblowing policy was proposed by
  the board of managers, not the audit committee (81). Key not changed.
- HOLD-OUT 7 RESULT (Wiqaa; run ONCE by Rifal 2026-11-27 00:48, the first and only run, v11.3, gpt-6.1-sol, effort
  medium, 1 run, $0.53) - the reportable number for v11.3: FAIL on the missed-gap criterion. Status 25/25 = 100%;
  elements exact 107/116 = 92%, gap/no-gap right 107/116 = 92%; missed gaps 3 (H14 POL-03 70(d)(1), (2), (3));
  invented gaps 6 (H12 32(d), 64(a), 65(a)(12); H14 70(a); H23 73(1); H24 81(1)); quote check overruled 0.
  Cause of the 3 misses: the MODEL answered 'missing' (right by the key: page 47 never says that relatives',
  controlled companies' or concert parties' holdings count towards the 5%), and the RE-CHECK changed all three to
  'covered', quoting the 5% notification sentence and noting that the attribution "is a regulation-fixed rule ...
  and need not be repeated". Error class: the re-check's "detail fixed by the regulation" exemption applied to an
  element the policy itself must state. The item status stayed right (Partially Met through 72(b), 72(c)), so the
  score did not move, but the criterion counts elements. Recorded as it is; the key and the system are not changed
  based on it, and hold-out 7 is development data from now on.
  Same documents through the full app (Rifal, company named "شركة الافق", 13 files): the 25 MODEL rows give the
  key's statuses; overall 68.4% Medium; LR-01 Insufficient Evidence because the expected market value was left
  empty in the profile (a CODE row, not the model).
- v11.4 (one change, tied to the error class of hold-out 7): criteria written 2026-11-28 BEFORE any code change or
  run (Maha asked for the fix the same night).
  Change: the re-check prompt only (app/ai/prompts.py, RECHECK_PROMPT). Its exemptions ("a detail the regulation
  itself fixes": a definition, how a threshold is measured, an exact name) apply to a detail INSIDE an element; when
  the element's own text IS that rule (for example 70(d): whose holdings count towards a person's interest), the
  company's document must state it, and its absence stays a reason for found: false. The first-pass prompt, the
  guidance and every code check are unchanged.
  Evidence before the change: all 24 re-check flips in the recorded sol runs here (v11, v11.1, v11.2, v11.3; munjid,
  holdout 1-7): 21 used the exemptions on a detail inside an element (Authority powers in 63(d), law names in 66(a)(2))
  or found the text; only the 3 hold-out 7 flips (70(d)(1)-(3)) used it on an element that is itself the rule.
  Pass criteria, all required: (1) ONE run of v11.4 on the eight development sets (Munjid, Barqan, Rimaal, Nibras,
  Rafeef, Murooj, Madarij, Wiqaa; 191 cases): missed gaps 0 over all keyed elements; (2) status not below v11.3 on
  each group: six older sets >= 135/143, Madarij >= 21/23, Wiqaa = 25/25; (3) Wiqaa H14 70(d)(1)-(3) end as missing;
  (4) invented gaps over the eight sets <= 44 (v11.3: 27 + 6 + 6 = 39, plus 5 for run-to-run noise). If any fails,
  v11.4 is not adopted, the system stays v11.3, and the result is reported as it is, without tuning on these sets.
  The reportable number then comes from a NEW hold-out 8, built like hold-out 7 and run ONCE with v11.4:
  pass = 0 missed gaps and status >= 85%.
- HOLD-OUT 8 (fifth ARABIC company): built 2026-11-28 while the v11.4 regression runs, like hold-out 7 (isolated
  writer that sees only the writer spec and the verbatim requirements; key labelled blind by two reviewers, disputes
  settled by two arbiters; writer's notes sealed). Rifd Medical Supplies (شركة رفد للتجهيزات الطبية), family-owned
  parent LLC with two wholly owned subsidiaries, government licences, no employee share plan, no restructuring;
  59 pages, 22 cases. Profile chosen as the most common Saudi IPO candidate (a family group); the writer was not told
  about 70(d) or the v11.4 change. It is run ONCE with v11.4 only if v11.4 meets its criteria above:
  `python -m scripts.evaluate_test_set --pdf data/tests/holdout8/Holdout_data_room.pdf --test-set data/tests/holdout8_test_set.json --repeat 1 --effort medium`
  Pass = 0 missed gaps over all keyed elements AND status >= 85% (accepted second readings counted as before). Its
  result is reported as it is; no change to the system based on it.
  Key ready (2026-11-28): 22 cases (15 Met, 4 Partially Met, 3 Not Met), 112 elements; the two blind reviewers agreed
  on 111; the other (H09 POL-01 65(a)(21), the reasons for a rejection decision left out) settled by both arbiters as
  partly. Checked against the writer's sealed notes AFTER the key was final: 21/22 match; H20 CG-08 (writer: partly
  met, key: Not Met) because the writer's own text makes internal audit report to the CEO, who also sets its pay
  (73(2), 73(3) violated); under the strict status rule any violated element gives Not Met. Key not changed. NOT RUN: v11.4 was not adopted (below), so hold-out 8 stays unseen and is kept for the next
  system change, with criteria to be written before that change.
- v11.4 REGRESSION RESULT (2026-11-28, run once by Maha, gpt-6.1-sol, effort medium, ONE run, eight sets, 191 cases,
  1,019 keyed elements, $4.33): criteria NOT MET. (1) missed gaps 0: PASS. (2) six older sets 134/143 (v11.3: 135):
  FAIL by one case (Munjid 25/25, Barqan 24/25, Nibras 20/22, Rimaal 23/23, Rafeef 20/23, Murooj 22/25); Madarij
  21/23: PASS; Wiqaa 24/25: FAIL. (3) Wiqaa H14 70(d)(1)-(3) missing: PASS (the targeted error is fixed).
  (4) invented gaps 47 (Munjid 6, Barqan 9, Nibras 6, Rimaal 3, Rafeef 4, Murooj 4, Madarij 9, Wiqaa 6): FAIL.
  The two new status misses are outside the changed prompt: Murooj H07 CHK-052 (first-pass verdict partly: the
  forecast ends 30 June 2028, the model reads it as short of 12 months after a Q3 2027 publication) and Wiqaa H07
  CHK-052 (the model said covered; the Arabic quote check rejected the quote, so Insufficient Evidence). The re-check
  changed one element in the eight sets (Rimaal H20 59(2) partly -> covered, accepted by the key); the rise in
  invented gaps is consistent with a stricter re-check that clears fewer 'partly' verdicts, the cautious direction.
  DECISION (2026-11-28, Maha, by the rules written before the run): v11.4 is NOT adopted; the system stays v11.3
  (PROMPT_VERSION v11.3). Reported as it is, no tuning on these sets. The v11.4 code stays on branch v11.4-recheck,
  unmerged; the run CSVs are in data/tests/v11.4_regression/. Report wording: v11.4 removed the hold-out 7 error but
  did not pass the no-regression criteria, so it was not adopted. The reportable numbers for v11.3 stay hold-out 7
  (status 25/25, 3 element-level missed gaps from the re-check).
- REAL COMPANY TRIAL (planned, v11.3): run through the full app, once; Maha writes the status answer key for every
  MODEL row that applies BEFORE the run, from the regulation text and the documents only. Files stay on her machine
  (personal data redacted, deleted after); only counts are shared. Status-level, one labeller: reported as a
  real-company trial, weaker than the hold-outs.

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

### Email, OTP and authentication code (owner: Dhuha)
- Dhuha (@DhuhaAlghamdi) owns the email, OTP and authentication code listed below.
- Before changing any of these files, stop and tell the user: "This file belongs to Dhuha's email/OTP/auth code.
  Inform Dhuha before changing it." Continue only if the user confirms that Dhuha knows.
- Any PR that changes one of them mentions @DhuhaAlghamdi in its description and says what changed in those files.
- The files:
  - Backend: `backend/app/routes/auth.py`, `backend/app/services/auth.py`, `backend/app/services/otp.py`,
    `backend/app/services/email_sender.py`, `backend/app/services/email_templates.py`, `backend/app/auth_models.py`,
    `backend/app/auth_schemas.py`, `backend/app/settings.py`, `backend/scripts/preview_email.py`,
    `backend/tests/test_auth_otp.py`, `backend/tests/test_password_reset.py`, `backend/tests/test_email_sender.py`,
    `backend/tests/test_email_template.py`.
  - Frontend: `analysis-app/src/auth/`, `analysis-app/src/services/auth.ts`, `analysis-app/src/types/auth.ts`,
    `analysis-app/src/layouts/AuthLayout.tsx`, `analysis-app/src/utils/passwordRules.ts`, and the pages in
    `analysis-app/src/pages/login/`, `register/`, `verify/`, `forgot-password/` and `reset-password/`.
- `backend/app/routes/auth.py` also holds `/auth/me` and `/auth/accept-policy` (policy consent), so a change to the
  policy consent endpoints falls under this rule too.

### Local servers
- Don't stop or restart anything already running on ports 8000 or 5173; those are the developer's own servers. Use other ports for your own tests.
