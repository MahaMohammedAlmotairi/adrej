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
  scripts/           One-off scripts (checklist import)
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
