# Adrej: An AI-Powered IPO Readiness Evaluation System

CPIT 499 graduation project (Group 5, King Abdulaziz University, Fall 2026), supervised by Dr. Suhair Alshehri.

Adrej helps Saudi Limited Liability Companies (LLCs) check whether they are ready to list on the Main Market. A company answers a few readiness questions and uploads its documents. An LLM then analyses them against the Capital Market Authority (CMA) Rules on the Offer of Securities and Continuing Obligations (ROSCO), identifies compliance gaps, and produces a readiness score with recommendations and a downloadable Arabic report.

> **Disclaimer:** Adrej is an assistive pre-assessment tool. It is not an official CMA approval of listing and does not replace review by qualified advisors.

## Contents

- [Scope](#scope)
- [Features](#features)
- [How the evaluation and score work](#how-the-evaluation-and-score-work)
- [Tech stack](#tech-stack)
- [Project structure](#project-structure)
- [Setup on Windows](#setup-on-windows)
- [Configuration reference (`.env`)](#configuration-reference-env)
- [Tests](#tests)
- [Security and privacy](#security-and-privacy)
- [Readiness report PDF](#readiness-report-pdf)
- [Interface: languages and themes](#interface-languages-and-themes)
- [Known limitations and future work](#known-limitations-and-future-work)
- [Notes](#notes)

## Scope

- **Company type:** Limited Liability Company (LLC).
- **Market:** Main Market only. The API refuses Nomu.
- **Regulation:** CMA ROSCO, Parts 1, 4 and 7, using the readiness checklist v8 (282 rows, `backend/data/`).
- **Stage:** pre-advisor documents only. The steps after appointing advisors (advisor letters, prospectus draft, underwriting) appear in the report as an unscored roadmap ("الخطوات التالية بعد تعيين المستشارين").
- **Applicability:** the readiness answers (for example employee share plan, restructuring, government approvals) decide which requirements apply to the company.

## Features

- **Accounts:** sign-up, email one-time code (OTP), sign-in, sign-out and password reset.
- **Consent:** the terms of use and privacy policy must be accepted before any document is uploaded, because document text is sent to an external AI model (OpenAI API).
- **Guided analysis:** readiness questions → document upload → analysis. The answers are saved on the company and pre-filled next time.
- **Per-requirement evaluation:** every requirement is Met, Partially Met, Not Met or Insufficient Evidence, linked to the regulation text and to the evidence (quote, file and page) it was based on.
- **Readiness score and level**, computed by code with fixed rules (see below).
- **Gaps and recommendations** in Arabic, with filters and an accordion per article.
- **Readiness report**, on screen and as a server-generated PDF with real Arabic text.
- **Encryption at rest** for uploaded files and document text.
- **Interface in Arabic or English, light or dark theme.**

## How the evaluation and score work

1. Text is extracted from each uploaded PDF (PyMuPDF), page by page.
2. The LLM gives one verdict per regulation element, with a quote from the documents as evidence. Quotes are verified against the extracted text.
3. Code derives each requirement's status from its element verdicts.
4. Code computes the score (`backend/app/services/scoring.py`):
   - Status points: Met = 1, Partially Met = 0.5, otherwise 0.
   - Axis weights: 35 / 25 / 20 / 20.
   - Score = Σ(axis score × weight) ÷ the sum of the scored axes' weights.
   - Readiness level bands at 80 and 50, read from the stored score (one decimal).
   - The score is shown as stored, never rounded to a whole number: at most one decimal and no trailing ".0"
     (80.9 → "80.9%", 81.0 → "81%"), the same on the result page, the history list, the report page, the summary and
     the PDF (`formatPercent` in `analysis-app/src/utils/format.ts`, `format_number` in `backend/app/services/report.py`).
   - A failed critical requirement caps the score.
5. The report summary, strengths, highlights, general recommendation and roadmap are written by code (`backend/app/services/report.py`, `report_pdf.py`), not by the model.

Because the score is computed by code, the same verdicts always give the same score, and every number can be traced back to the rules.

> **Insufficient Evidence is not Not Met.** When no adequate evidence is found, the requirement is reported as "لا توجد أدلة كافية" (Insufficient Evidence), never as non-compliance. The two are always counted apart.

## Tech stack

| Layer | Technology |
|---|---|
| Backend API | Python, FastAPI, Uvicorn |
| Database | SQLite, SQLAlchemy |
| Text extraction | PyMuPDF |
| AI evaluation | OpenAI API |
| Report PDF | Playwright (headless Chromium) |
| Encryption | `cryptography` (Fernet) |
| Frontend | TypeScript, Vite (`analysis-app/`) |
| Font | IBM Plex Sans Arabic (SIL Open Font License), self-hosted |

## Project structure

```
backend/
  app/
    main.py            FastAPI entry point
    models.py          Database tables
    schemas.py         API request/response shapes
    policy.py          Current version of the terms of use and privacy policy
    migrations.py      Adds missing columns to an older database at start-up
    errors/
      documents.py     Document upload/lookup errors (one JSON handler in main.py)
    routes/            API endpoints
    services/          Business logic
      scoring.py       Status points, axis weights, level bands, critical-item cap
      report.py        Report summary and data (written by code)
      report_pdf.py    Server-side readiness report PDF
      crypto.py        Encryption at rest
      ...              Upload, storage, text extraction
    assets/fonts/      Font embedded in the PDF
  data/                CMA readiness checklist (Excel)
  scripts/             Checklist import, AI evaluation, system, performance and browser tests
  tests/               Unit and integration tests (pytest)
  requirements.txt     Python dependencies
  .env.example         Template for your local .env (placeholders only)
analysis-app/
  src/
    pages/             Pages (results dashboard: pages/results/dashboard.ts)
    services/          API calls
    config/            Interface strings (strings.ts Arabic, strings.en.ts English)
    assets/fonts/      Self-hosted font (the app works offline)
  README.md            Frontend details, including "Languages and themes"
```

## Setup on Windows

Run every backend command from the `backend/` folder with the virtual environment activated.

### 1. Install Python and Node.js

Download Python 3.12 or newer from <https://www.python.org/downloads/> (the project is developed on 3.14). During installation, tick **"Add python.exe to PATH"**.

Install the LTS version of Node.js from <https://nodejs.org/> for the frontend.

Check both in a new PowerShell window:

```powershell
python --version
node --version
```

### 2. Get the code

```powershell
git clone <repository-url>
cd adrej\backend
```

### 3. Create and activate a virtual environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

If PowerShell says running scripts is disabled, run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Your prompt should now start with `(.venv)`. Activate the venv every time you open a new terminal.

### 4. Install dependencies

```powershell
pip install -r requirements.txt
playwright install chromium
```

The second command downloads the headless Chromium (about 150 MB, once) that makes the readiness report PDF on the server. Without it, or when `playwright` itself is missing from the venv (an old venv: run `pip install -r requirements.txt` again), the app works but "تنزيل التقرير (PDF)" answers `503 report_engine_unavailable`.

On Linux, Playwright also needs the system library `libatomic` (Fedora: `sudo dnf install libatomic`).

### 5. Create your `.env` and encryption key

Copy `backend/.env.example` to `backend/.env`, then generate your own encryption key:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

```
FILE_ENCRYPTION_KEY=<the printed key>
```

Uploaded files and document text are stored encrypted, and the server will not start without a key. Each teammate generates their **own** key for their own local database and uploads. Keys are never shared, sent in chat or committed (`.env` is git-ignored; `.env.example` holds only a placeholder).

Also add your OpenAI API key to `.env` as `OPENAI_API_KEY`.

> **Warning:** encrypted data can only be read with the **same key** that encrypted it. If the key is lost or changed, the stored documents and results can no longer be read (the app answers `decryption_failed`, and only deleting still works). The same holds for a database or `uploads/` folder copied from a teammate. Keep a copy of your key somewhere safe. Without it, start again with a new key and an empty `adrej.db` and `uploads/`.

Data you saved before encryption was added is encrypted automatically the first time the server starts with a key (the log says how many values and files). Make a copy of `adrej.db` and `uploads/` first if you want a fallback, and delete that copy afterwards: it still holds the text unencrypted.

### 6. Set up email for the verification codes

Sign-up, sign-in and password reset send a one-time code by email. In `backend/.env` set `EMAIL_BACKEND`; the server will not start without it:

- `EMAIL_BACKEND=smtp` emails the codes. Fill in `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` and `SMTP_FROM` (the comments in `backend/.env.example` show the Gmail values). A Gmail account needs an **App Password**, not the normal password. Port 587 uses STARTTLS, port 465 uses SSL.
- `EMAIL_BACKEND=console` is for local development only: the code is written to the server log and **nothing is emailed**. The server warns about it at every start.

If an SMTP setting is missing, the server stops at start-up and names it. If a send fails (wrong password, no connection), the user gets `502 email_send_failed` ("The verification email could not be sent. Try again.") and the log shows the error type and the server's reply code, never the code, the recipient or the password.

### 7. Import the checklist

```powershell
python -m scripts.import_checklist
```

This creates the SQLite database (`backend/adrej.db`) and loads the 282 checklist rows (checklist v8). It is safe to run again. Run it again after pulling a change to the checklist.

An older `adrej.db` (made with an earlier checklist version) needs no reset: at start-up the app adds every column the current tables are missing (`app/migrations.py`, `add_missing_columns`), then this import fills the checklist columns.

### 8. Start the backend

```powershell
uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000/docs> to see and try every endpoint in the Swagger UI.

### 9. Start the frontend

In a second terminal:

```powershell
cd adrej\analysis-app
npm install
npm run dev
```

Open the address Vite prints (by default <http://localhost:5173>). Keep the backend running on port 8000.

## Configuration reference (`.env`)

| Variable | Required | Purpose |
|---|---|---|
| `FILE_ENCRYPTION_KEY` | Yes | Fernet key for encryption at rest. Your own, never shared. |
| `EMAIL_BACKEND` | Yes | `smtp` (send real emails) or `console` (development only, codes in the log). |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | With `smtp` | Mail server settings. Gmail needs an App Password. |
| `OPENAI_API_KEY` | For live analysis | OpenAI API key used for the document analysis. |

## Tests

All test scripts start the app on their own port with a temporary database and upload folder, so `adrej.db`, `uploads/` and your servers on 8000/5173 are not touched. Their shared set-up is `scripts/test_server.py`, which also accepts the privacy policy for every account the scripts create (`accept_policy`).

| Test | Command (from `backend/`) | Notes |
|---|---|---|
| Unit and integration | `python -m pytest` | |
| System test | `python -m scripts.system_test` | Black-box, end to end over HTTP. Scenarios ST-01 to ST-08, mapped to the report's FR1 to FR7 and NFR3. ST-08 checks that nothing can be saved before the privacy policy is accepted. Free by default: only the model step is replaced, returning Rimaal's answer-key statuses; everything else is the real app. |
| System test, live | `python -m scripts.system_test --ai live` | Runs ST-01a with the real OpenAI API (about USD 0.25). |
| Performance test | `python -m scripts.performance_test` | `--ai live` for one real assessment. |
| Browser checks | see below | 58 PASS/FAIL checks on synthetic Rimaal test data. |
| Frontend checks | `npm run check:i18n` and `npm run check:contrast` (from `analysis-app/`) | Arabic/English switch, module-level string references, Arabic text left in the code; WCAG AA contrast in light and dark. |

The system and performance tests use ports 8766 and 8765. Results are saved to `backend/results/system/` and `backend/results/performance/` (not committed).

**Browser checks** (results pages, gaps list, recommendations filters, PDF download and sidebar), in two terminals from `backend/`:

1. `python -m scripts.live_run` starts a test server on port 8795 with one completed analysis (free: answer-key statuses, no quotes; `--ai live` for real model output, about USD 0.5–1) and a second, always free one (market value and public float empty) for the filter-reset check. It keeps serving until Ctrl+C.
2. When it says READY: `python -m scripts.ui_check` starts its own Vite server on port 5180, runs the checks in headless Chromium and stops Vite. It needs `npm install` in `analysis-app/` and `playwright install chromium`. Screenshots and the downloaded PDF go to `backend/results/ui/` (not committed). The evidence check is only meaningful with `--ai live`, because the free stub has no quotes.

**Upload list:** only pre-advisor documents can be uploaded. `GET /document-types` lists the document types that are the evidence of a scored requirement. An upload of any other type (for example advisor letters, the prospectus draft, underwriting agreements) is refused with `422 document_type_not_allowed`.

**Document errors** (`backend/app/errors/documents.py`): every upload or lookup error has the project's error shape, `{"detail": {"code", "message", ...}}`, from one handler in `app/main.py`. An upload stays all or nothing, and an error about one file names it in `file_name` (the user's own file name, never the server path); the screen shows that name in the message.

| Code | HTTP | When |
|---|---|---|
| `document_type_not_allowed` | 422 | Type not offered by `GET /document-types` |
| `too_many_files` | 400 | More than 20 files in one request (`max_files`) |
| `file_too_large` | 413 | A file over 50 MB (`max_mb`) |
| `empty_file` | 422 | An empty file |
| `unsupported_file_type` | 415 | Not a PDF (first bytes are not `%PDF-`) |
| `password_protected_file` | 422 | The PDF needs a password to open |
| `corrupted_file` | 422 | PyMuPDF cannot read the PDF (`FileDataError`, `FzErrorBase`); its message is never sent, only its type is logged. Any other exception is not caught (a bug, answered 500) |
| `document_not_found` | 404 | Missing, or belongs to another company (same answer) |
| `document_storage_failed` | 500 | The encrypted file could not be written; the error type is logged, never the path |

**Unexpected errors:** any exception no other handler answers (a bug) gives `500 {"detail": {"code": "internal_error", "message"}}` (`app/main.py`), never the exception's text. The server logs one line with the exception type and the route, and keeps the traceback in its own log; an upload that fails this way keeps nothing (no file, no row).

A scanned PDF with little text is still accepted, with a `warning`. If a document's file cannot be removed after its rows were deleted, the delete still succeeds and the server logs a warning with the document id and error type. If a failed upload's already stored files cannot be removed during the clean-up, the user still gets the error that stopped the upload, and the server logs each file's position in the upload and the error type.

## Security and privacy

### Encryption at rest

`backend/app/services/crypto.py`, Fernet from the `cryptography` library, key in `FILE_ENCRYPTION_KEY`.

- **Encrypted:**
  - Uploaded PDFs, written as `uploads/<company>/<random>.pdf.enc`. The text is extracted from the upload in memory, and no decrypted copy is ever written to disk.
  - In the database: the document text (`documents.extracted_text`, `document_pages.text`) and everything the analysis saves about it (`assessment_results.evidence`, `gap`, `recommendation`, `gap_ar`, `recommendation_ar`; `assessment_elements.quote`, `note`, `note_ar`).
  - These are decrypted in memory only when read. The columns stay `TEXT` (a Fernet token is base64 text), so no column type changed. Never filter or measure them in SQL.
- **Start-up:** a missing or invalid key stops the server with a message that never shows the key. Data saved before this change is encrypted automatically at start-up (files recognised by `%PDF-`, rows by not being Fernet tokens). This is safe to run again. Values that look encrypted but do not decrypt are left as they are.
- **Errors:** data modified on disk or read with another key gives `500 {"detail": {"code": "decryption_failed"}}`, and the server keeps running. Deleting a document never decrypts it, so deletion still works.
- **Not encrypted:** file names (`original_name`), the company name and profile answers, and user emails. Old backups (`*.db.bak`, git-ignored) made before this change still hold plaintext: delete them.

### Terms of use and privacy policy

- After login the user must accept the current version (`app/policy.py`, `CURRENT_POLICY_VERSION`) before uploading documents, saving the readiness answers (`PUT /profile`) or starting an analysis (`POST /assessments`). Otherwise the backend refuses with `403 policy_not_accepted`. Reading and deleting stay open.
- Each acceptance is a row in `policy_acceptances` (user, version, time, language) and is never changed or deleted.
- `POST /auth/accept-policy {"policy_version", "language"}` records it. `language` is the interface language the text was shown in, `"ar"` or `"en"`; anything else is 422. Rows saved before 2026-11-28 have NULL.
- `/auth/me` returns `policy_accepted`, `policy_accepted_at`, `policy_accepted_language` and `current_policy_version`.
- The text is in `analysis-app/src/config/strings.ts` (Arabic) and `strings.en.ts` (English), under `strings.policy`. Any change to it in either language needs a new version, both languages must say the same thing, and every user is asked again.

### General

- Users only see their own company's data: every endpoint that reads or changes a company's profile, documents, assessments or report checks that it belongs to the signed-in user (another company's id answers 404). Only `/health` (server status), `/requirements` and `/document-types` (the checklist) are open without sign-in; none of them returns company data.
- API keys, `.env`, the database and uploaded documents are never committed, and document content is never written to logs.
- HTTPS is out of scope: the system runs on localhost only.
- A server answer that is not the backend's JSON error (for example a bare 500 page) shows «أعاد الخادم استجابة غير متوقعة (رمز N)» with its HTTP status, and only the status is written to the browser console, never the body.

## Readiness report PDF

`GET /assessments/{id}/report.pdf`, `backend/app/services/report_pdf.py`.

- Made on the server with Playwright (headless Chromium) from the saved assessment, so the Arabic is real text (selectable, right-to-left) with IBM Plex Sans Arabic embedded (`backend/app/assets/fonts`).
- Only for the signed-in user's own completed assessment: 404 for another company's, `409 report_not_ready` while it runs.
- Made in memory and sent with `Cache-Control: no-store`. It is never written to disk, and nothing of its content is logged. Chromium runs with JavaScript off and every network request blocked.
- Language: `?lang=ar` (default) or `?lang=en`; the app sends the interface language, so the report is Arabic in the Arabic interface and English in the English one (any other value: 422). Arabic uses the Arabic texts of the results (`title_ar`, `gap_ar`, `note_ar`, `recommendation_ar`, short titles); English uses the English the evaluation itself wrote (`title`, `gap`, `note`, `recommendation`) and the backend's status names, left to right. Same sections, numbers and rules in both.
- File name: `تقرير-الجاهزية-<company>-<YYYY-MM-DD>.pdf`, in English `Readiness-Report-<company>-<YYYY-MM-DD>.pdf` (Riyadh date, characters that are invalid in file names removed).
- The downloaded PDF is always light theme.

**Layout:**

1. Cover: company, report date (Riyadh time), report number `ADR-<year>-<assessment id>`, the regulations the requirements come from, «سري».
2. Contents.
3. Executive summary: score, level, met / scored, high-priority count, strengths, highlights, general recommendation.
4. Scope and methodology: how each kind of requirement is checked; status points and level bands in two tables; the score formula and the critical-item cap, all read from `app/services/scoring.py`.
5. Results: axes, critical items, status distribution.
6. Detailed findings: each article not met with its verdict, `note_ar` and verified quote with file and page; covered articles with a verified quote; `recommendation_ar` (English as a fallback).
7. Roadmap: high-priority gaps, then medium, then the after-advisor steps.
8. Appendix A (every requirement), Appendix B (documents), disclaimer.

Strengths, highlights, the general recommendation and the roadmap are fixed rules in code (docstrings of `strengths`, `highlights`, `general_recommendation`, `roadmap_html`), with no model call. "غير مستوفى" (Not Met) and "لا توجد أدلة كافية" (Insufficient Evidence) are always apart. The footer («أدرج · سري», page / pages) is drawn by CSS `@page` margin boxes in the embedded font, because Playwright's footer template cannot load it.

**On-screen results:** the result page shows the score, the readiness level and one bar per axis. The report page starts with the executive summary (score gauge, the summary text written by the backend, counts). The gaps list (cards under axis headings, filters, an accordion with each article's verdict, regulation text and evidence) is ordered by `analysis-app/src/pages/results/dashboard.ts`. The PDF has its own consulting-style layout; the on-screen report is separate.

## Interface: languages and themes

- Arabic (default, right-to-left) or English; light or dark theme (default: the system setting).
- Switched in the app header, the auth pages and the landing page, and kept in the browser.
- UI only: the analysis and the prompts are unchanged. The report (on screen and the downloaded PDF) follows the interface language (2026-12-01) and the on-screen report follows the theme.
- The font is self-hosted (`analysis-app/src/assets/fonts`), so the app works offline.
- How it works and how to add a string: `analysis-app/README.md`, "Languages and themes".

## Known limitations and future work

- **Encryption:** one key for all data (no per-company keys); losing the key loses the stored data. Future work: envelope encryption (a data key per company or file, wrapped by a master key).
- **Not encrypted:** file names, company name, profile answers, user emails.
- **PDF text extraction:** text extraction tools (PyMuPDF, and the search in Chrome's PDF viewer, PDFium) misorder the letters inside some joined Arabic letter pairs (for example شر، ين، لى). Measured 2026-11-27 on the same sentence: Chromium 4/7 words found by PDFium search, WeasyPrint 1/7. The text itself is correct and the font is embedded.
- **Scope:** LLC and Main Market only; pre-advisor documents only.
- **No HTTPS:** localhost only.

## Notes

- Run all backend commands from the `backend/` folder with the venv activated.
- The database (`*.db`), uploaded files (`backend/uploads/`), `.venv/`, `.env` and test results (`backend/results/`) are not committed. Each teammate has their own local copies.
- Never commit API keys. Put them in `.env`, which is git-ignored.
