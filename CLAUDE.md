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

- `backend/` — FastAPI backend (`app/`), scripts (`scripts/`), and the checklist used by the code (`data/Adrej_CMA_Readiness_Checklist_v6.xlsx`).

### Backend commands (run from `backend/`)

- Activate venv: `.venv\Scripts\Activate.ps1` (PowerShell)
- Install deps: `pip install -r requirements.txt`
- Import checklist (idempotent upsert by checklist_id): `python -m scripts.import_checklist`
- Run server: `uvicorn app.main:app --reload` (Swagger UI at http://127.0.0.1:8000/docs)

## Git conventions

- Do NOT add `Co-Authored-By` trailers or any AI/Claude attribution to commit messages or PR descriptions. This is also enforced in `.claude/settings.json` (`attribution.commit` / `attribution.pr` set to empty).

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

- The checklist is now "Adrej_CMA_Readiness_Checklist_v6.xlsx" (282 items: 264 ROSCO items + 15 Listing Rules / Governance additions + 3 Part 7 policy checks). It is the single source of truth: edit the Excel, then re-run the import script.
- Column "evidence_document" maps each item to the document type that proves it. The "Evidence Types" sheet lists all types.
- Column "evaluated_by" decides who evaluates each item: MODEL (AI evaluator), DOC (is the document uploaded?), CODE (rule engine compares a company profile value), INFO (not scored).

### Items excluded from scoring

- Items with evidence_document = "none" (definitions, CMA process, advisor obligations, debt instruments, SPE, already-listed or foreign issuers) are excluded from the score and shown in the report as "Informational / Not applicable".
- "Reference (Annex Pointer)" items are context only, not scored.
- Conditional items (Article 49 supplementary prospectus, Article 53 employee share schemes) are excluded unless the company states they apply.
- CHK-045 (must be a joint stock company) is the mandatory first step, not scored.

### Part 7 (continuing obligations)

- Not scored item by item. Evaluated as 3 documents: disclosure policy, insider trading / blackout policy, and shareholder register.
- The Part 7 checklist items are used as a coverage list: the LLM checks whether each policy covers the required events and obligations.

### Scoring

- Item points: Met = 1, Partially Met = 0.5, Not Met / Insufficient Evidence = 0.
- Score groups and weights:
  - Eligibility (financial statements, operating history, working capital, senior executives' expertise): 35%
  - Corporate documents & governance (CR, articles of association, governance documents, board information, corporate approvals): 25%
  - Post-listing readiness (Part 7 policies): 20%
  - Filing preparation (advisors, prospectus, filing documents, underwriting): 20%
- Each group score = earned points / scoreable points in that group. Overall score = weighted sum of group scores.
- Readiness levels: High >= 80%, Medium 50-79%, Low < 50%.
- Critical items: if CHK-047 (operating history), CHK-048 (3 years of audited financial statements), or CHK-052 (working capital) is Not Met, the overall level is capped at Low regardless of the percentage.

### Document classification

- On upload, the user selects the document type from a dropdown using the evidence_document values (excluding "none").
- Automatic document classification by AI is listed as Future Work.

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