# Adrej: An AI-Powered IPO Readiness Evaluation System

CPIT 499 graduation project (Group 5, King Abdulaziz University, Fall 2026), supervised by Dr. Suhair Alshehri.

Adrej helps Saudi Limited Liability Companies (LLCs) check whether they are ready to list on the Main Market. A company creates a profile and uploads its documents. An LLM then analyses them against the Capital Market Authority (CMA) Rules on the Offer of Securities and Continuing Obligations (ROSCO), identifies compliance gaps, and produces a readiness score with recommendations.

**Tech stack:** Python, FastAPI, SQLite, SQLAlchemy, PyMuPDF (PDF text extraction), OpenAI API. The React frontend is planned.

See [CLAUDE.md](CLAUDE.md) for the project scope, scoring rules, and design decisions.

## Project structure

```
backend/
  app/
    main.py          FastAPI entry point
    models.py        Database tables
    schemas.py       API request/response shapes
    policy.py        Current version of the terms of use and privacy policy
    routes/          API endpoints
    services/        Business logic (upload, storage, text extraction)
  data/              CMA readiness checklist (Excel)
  scripts/           Scripts (checklist import, AI evaluation, system and performance tests)
  requirements.txt   Python dependencies
```

## Setup on Windows

### 1. Install Python

Download Python 3.12 or newer from <https://www.python.org/downloads/> (the project is developed on 3.14). During installation, tick **"Add python.exe to PATH"**.

Check it in a new PowerShell window:

```powershell
python --version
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

The second command downloads the headless Chromium (about 150 MB, once) that makes the readiness report PDF on the
server. Without it, or when `playwright` itself is missing from the venv (an old venv: run
`pip install -r requirements.txt` again), the app works but "تنزيل التقرير (PDF)" answers
`503 report_engine_unavailable`.
On Linux, Playwright also needs the system library `libatomic` (Fedora: `sudo dnf install libatomic`).

### 5. Create your encryption key

Uploaded files and document text are stored encrypted, and the server will not start without a key. Generate
your own key and put it in `backend/.env` (copy `backend/.env.example` if you have no `.env` yet):

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

```
FILE_ENCRYPTION_KEY=<the printed key>
```

Each teammate generates their **own** key for their own local database and uploads: keys are never shared, sent in
chat or committed (`.env` is git-ignored; `.env.example` holds only a placeholder).

> **Warning:** encrypted data can only be read with the **same key** that encrypted it. If the key is lost or
> changed, the stored documents and results can no longer be read (the app answers `decryption_failed`, and only
> deleting still works); the same holds for a database or `uploads/` folder copied from a teammate. Keep a copy of
> your key somewhere safe. Without it, start again with a new key and an empty `adrej.db` and `uploads/`.

Data you saved before this change is encrypted automatically the first time the server starts with a key (the log
says how many values and files). Make a copy of `adrej.db` and `uploads/` first if you want a fallback, and delete
that copy afterwards: it still holds the text unencrypted.

### 6. Set up email for the verification codes

Sign-up, sign-in and password reset send a one-time code by email. In `backend/.env` set `EMAIL_BACKEND`; the
server will not start without it:

- `EMAIL_BACKEND=smtp` emails the codes. Fill in `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` and
  `SMTP_FROM` (the comments in `backend/.env.example` show the Gmail values). A Gmail account needs an
  **App Password**, not the normal password. Port 587 uses STARTTLS, port 465 uses SSL.
- `EMAIL_BACKEND=console` is for local development only: the code is written to the server log and **nothing is
  emailed**. The server warns about it at every start.

If an SMTP setting is missing the server stops at start-up and names it. If a send fails (wrong password, no
connection), the user gets `502 email_send_failed` ("The verification email could not be sent. Try again.") and the
log shows the error type and the server's reply code, never the code, the recipient or the password.

### 7. Import the checklist

This creates the SQLite database (`backend/adrej.db`) and loads the 282 checklist rows (checklist v8). It is safe to run again.

An older `adrej.db` (made with an earlier checklist version) needs no reset: at start-up the app adds every column
the current tables are missing (`app/migrations.py`, `add_missing_columns`), then this import fills the checklist
columns. Run it again after pulling a change to the checklist.

```powershell
python -m scripts.import_checklist
```

### 8. Start the server

```powershell
uvicorn app.main:app --reload
```

### 9. Open the API docs

Go to <http://127.0.0.1:8000/docs> to see and try every endpoint in the Swagger UI.

## Tests

- Unit and integration tests: `python -m pytest`
- System test (black-box, end to end over HTTP, scenarios ST-01..ST-08 mapped to the report's FR1-FR7 and NFR3;
  ST-08 checks that nothing can be saved before the privacy policy is accepted):
  `python -m scripts.system_test` (free: the model step returns Rimaal's answer-key statuses);
  `python -m scripts.system_test --ai live` runs ST-01a with the real OpenAI API (about USD 0.25).
- Performance test: `python -m scripts.performance_test` (`--ai live` for one real assessment).
- Browser checks of the results pages, gaps list, recommendations filters, PDF download and sidebar (58 PASS/FAIL checks, synthetic Rimaal
  test data only), in two terminals from `backend/`:
  1. `python -m scripts.live_run` starts a test server on 8795 with one completed analysis (free: answer-key
     statuses, no quotes; `--ai live` for real model output, about USD 0.5-1) and a second, always free one (market
     value and public float empty) for the filter-reset check and keeps serving until Ctrl+C.
  2. When it says READY: `python -m scripts.ui_check` starts its own Vite server on 5180, runs the checks in
     headless Chromium and stops Vite. Needs `npm install` in `analysis-app/` and `playwright install chromium`.
     Screenshots and the downloaded PDF go to `backend/results/ui/` (not committed). The evidence check is only
     meaningful with `--ai live` (the free stub has no quotes).
- Both scripts accept the privacy policy for every account they create (`scripts/test_server.py`, `accept_policy`).
- Frontend checks, from `analysis-app/`: `npm run check:i18n` (Arabic/English switch, module-level string
  references, Arabic text left in the code) and `npm run check:contrast` (WCAG AA contrast, light and dark).
- Upload list: only pre-advisor documents can be uploaded. `GET /document-types` lists the document types that are
  the evidence of a scored requirement, and an upload of any other type (e.g. advisor letters, the prospectus draft,
  underwriting agreements) is refused with 422. The stage after the advisors stays in the report as next steps.

Both scripts start the app on their own port (8766 and 8765) with a temporary database and upload folder, so
`adrej.db`, `uploads/` and your servers on 8000/5173 are not touched. Their shared set-up is
`scripts/test_server.py`. Results are saved to `backend/results/system/` and `backend/results/performance/`
(not committed).

## Notes

- Run all commands from the `backend/` folder with the venv activated.
- The database (`*.db`), uploaded files (`backend/uploads/`), `.venv/`, and `.env` are not committed. Each teammate has their own local copies.
- Never commit API keys. Put them in a `.env` file, which is git-ignored.
- Readiness report PDF (`GET /assessments/{id}/report.pdf`, `backend/app/services/report_pdf.py`): made on the
  server with Playwright (headless Chromium) from the saved assessment, so the Arabic is real text (selectable,
  right-to-left) with IBM Plex Sans Arabic embedded (`backend/app/assets/fonts`, SIL Open Font License). Only the
  signed-in user's own completed assessment (404 for another company's, 409 `report_not_ready` while it runs). The
  PDF is made in memory and sent with `Cache-Control: no-store`; it is never written to disk and nothing of its
  content is logged. Chromium runs with JavaScript off and every network request blocked. File name:
  `تقرير-الجاهزية-<company>-<YYYY-MM-DD>.pdf` (Riyadh date, characters that are invalid in file names removed).
  Known limit: text extraction tools (PyMuPDF, and the search of Chrome's PDF viewer, PDFium) misorder the letters
  inside some joined Arabic letter pairs (e.g. شر، ين، لى); measured 2026-11-27 on the same sentence: Chromium 4/7
  words found by PDFium search, WeasyPrint 1/7. The text itself is correct and the font is embedded.
- Results pages: the result page shows the score, the readiness level and one bar per axis; the report starts with
  the executive summary (score gauge, the summary text written by the backend, counts). The summary counts "غير
  مستوفى" (Not Met) and "لا توجد أدلة كافية" (Insufficient Evidence) apart. The gaps list (cards under axis
  headings, filters, accordion with each article's verdict, regulation text and evidence) is ordered by
  `analysis-app/src/pages/results/dashboard.ts`. The server PDF has its own consulting-style layout (below); the
  report page on screen is unchanged.
- PDF layout (`report_pdf.py`, after the design reference): cover (company, report date in Riyadh time, report number
  `ADR-<year>-<assessment id>`, the regulations the requirements come from, «سري») → contents → 1. executive summary
  (score, level, met / scored, high-priority count, strengths, highlights, general recommendation) → 2. scope and
  methodology (how each kind of requirement is checked; status points and level bands in two tables, the formula
  Σ(axis score × weight) ÷ sum of the scored axes' weights and the critical-item cap, all read from
  `app/services/scoring.py`) → 3. results (axes, critical items, status distribution) → 4. detailed findings (each
  article not met with its verdict, `note_ar` and verified quote with file and page; covered articles with a verified
  quote; `recommendation_ar`, else English) → 5. roadmap (high, then medium gaps, then the after-advisor steps) →
  appendix A (every requirement) → appendix B (documents) → disclaimer. Strengths, highlights, the general
  recommendation and the roadmap are fixed rules in code (docstrings of `strengths`, `highlights`,
  `general_recommendation`, `roadmap_html`); no model call. "غير مستوفى" and "لا توجد أدلة كافية" are always apart.
  The footer («أدرج · سري», page / pages) is drawn by CSS `@page` margin boxes in the embedded font (Playwright's
  footer template cannot load it).
  The font is self-hosted (`analysis-app/src/assets/fonts`), so the app works offline.
- A server answer that is not the backend's JSON error (for example a bare 500 page) shows «أعاد الخادم استجابة غير
  متوقعة (رمز N)» with its HTTP status, and only the status is written to the browser console, never the body.
- Interface languages and themes (2026-11-27): Arabic (default, right-to-left) or English, light or dark (default:
  the system setting), switched in the app header, the auth pages and the landing page and kept in the browser.
  UI only: the analysis, the prompts and the server PDF are unchanged; the on-screen report stays Arabic, like the
  PDF, and follows the theme, while the downloaded PDF is always light. How it works and how to add a string: `analysis-app/README.md`, "Languages and themes".
- Encryption at rest (`backend/app/services/crypto.py`, Fernet from the `cryptography` library, key in
  `FILE_ENCRYPTION_KEY`). Encrypted: uploaded PDFs (written as `uploads/<company>/<random>.pdf.enc`; the text is
  extracted from the upload in memory, and no decrypted copy is ever written to disk) and, in the database, the
  document text (`documents.extracted_text`, `document_pages.text`) and everything the analysis saves about it
  (`assessment_results.evidence`, `gap`, `recommendation`, `gap_ar`, `recommendation_ar`;
  `assessment_elements.quote`, `note`, `note_ar`). These are decrypted in memory only when read. The columns stay
  `TEXT` (a Fernet token is base64 text), so no column type changed. Never filter or measure them in SQL.
  - Start-up: a missing or invalid key stops the server with a message that never shows the key. Data saved before
    this change is encrypted automatically at start-up (files recognised by `%PDF-`, rows by not being Fernet
    tokens). This is safe to run again. Values that look encrypted but do not decrypt are left as they are.
  - Data modified on disk or read with another key gives `500 {"detail": {"code": "decryption_failed"}}`, and the
    server keeps running. Deleting a document never decrypts it, so deletion still works then.
  - Not encrypted (known limitation): file names (`original_name`), the company name and profile answers, and user
    emails. Old backups (`*.db.bak`, git-ignored) made before this change still hold plaintext text: delete them.
  - Limitations: one key for all data (no per-company keys); losing the key loses the stored data. Future work:
    envelope encryption (a data key per company or file, wrapped by a master key). Encryption in transit (HTTPS) is
    out of scope: the system runs on localhost only.
- Terms of use and privacy policy: after login the user must accept the current version (`app/policy.py`,
  `CURRENT_POLICY_VERSION`) before uploading documents, saving the readiness answers (`PUT /profile`) or starting
  an analysis; the backend refuses these with 403 `policy_not_accepted` otherwise. Reading and deleting stay open.
  Each acceptance is a row in `policy_acceptances` (user, version, time, language), never changed or deleted.
  `POST /auth/accept-policy {"policy_version", "language"}` records it (`language` is the interface language the
  text was shown in, "ar" or "en"; anything else is 422; rows saved before 2026-11-28 have NULL); `/auth/me`
  returns `policy_accepted`, `policy_accepted_at`, `policy_accepted_language` and `current_policy_version`. The
  text is in `analysis-app/src/config/strings.ts` (Arabic) and `strings.en.ts` (English), `strings.policy` in
  both: any change to it in either language needs a new version, both languages must say the same thing, and
  every user is asked again.
