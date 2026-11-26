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
```

### 5. Import the checklist

This creates the SQLite database (`backend/adrej.db`) and loads the 282 checklist rows (checklist v8). It is safe to run again.

```powershell
python -m scripts.import_checklist
```

### 6. Start the server

```powershell
uvicorn app.main:app --reload
```

### 7. Open the API docs

Go to <http://127.0.0.1:8000/docs> to see and try every endpoint in the Swagger UI.

## Tests

- Unit and integration tests: `python -m pytest`
- System test (black-box, end to end over HTTP, scenarios ST-01..ST-08 mapped to the report's FR1-FR7 and NFR3;
  ST-08 checks that nothing can be saved before the privacy policy is accepted):
  `python -m scripts.system_test` (free: the model step returns Rimaal's answer-key statuses);
  `python -m scripts.system_test --ai live` runs ST-01a with the real OpenAI API (about USD 0.25).
- Performance test: `python -m scripts.performance_test` (`--ai live` for one real assessment).
- Check a real analysis against an answer key: after analysing a test company's documents in the app (for example
  Rimaal, `data/tests/holdout3/`), `python -m scripts.compare_with_key` compares the latest assessment in `adrej.db`
  with `data/tests/holdout3_test_set.json`: every MODEL status, missed gaps (must be 0) and invented gaps. It reads
  only; `--assessment N` and `--test-set` choose another one. DOC and CODE rows are listed to check by hand.
- Both scripts accept the privacy policy for every account they create (`scripts/test_server.py`, `accept_policy`).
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
- Terms of use and privacy policy: after login the user must accept the current version (`app/policy.py`,
  `CURRENT_POLICY_VERSION`) before uploading documents, saving the readiness answers (`PUT /profile`) or starting
  an analysis; the backend refuses these with 403 `policy_not_accepted` otherwise. Reading and deleting stay open.
  Each acceptance is a row in `policy_acceptances` (user, version, time), never changed or deleted.
  `POST /auth/accept-policy {"policy_version"}` records it; `/auth/me` returns `policy_accepted`,
  `policy_accepted_at` and `current_policy_version`. The text is in `analysis-app/src/config/strings.ts`
  (`strings.policy`): any change to it needs a new version, and every user is asked again.
