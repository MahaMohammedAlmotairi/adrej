# Adrej frontend (analysis-app)

React + Vite + TypeScript + Tailwind CSS + React Router. Arabic, right-to-left UI.
Sign-up and login (email + one-time code) use the real FastAPI backend. Analyses, history and
results still come from a mock layer in `src/services/`.

## Run

Start the backend first (from `backend/`, venv active):

```bash
uvicorn app.main:app --reload    # http://127.0.0.1:8000
```

With `EMAIL_BACKEND=console` in `backend/.env`, verification codes are printed in that terminal.

Then the frontend:

```bash
npm install
npm run dev      # http://localhost:5173
npm run build    # type-check + production build into dist/
npm run lint     # oxlint
```

The dev server proxies `/api/*` to `http://127.0.0.1:8000` (prefix stripped), so no CORS setup is needed.
Set `API_PROXY_TARGET` to proxy to another port, or `VITE_API_BASE_URL` (see `.env.example`) to call a backend directly.

## Structure

```
src/
  components/   shared UI pieces (Button, Input, FileUploadSlot, Tabs, ...)
  layouts/      AppLayout (sidebar + content)
  pages/        one folder per screen
  services/     API functions; mock now, real later
  types/        Analysis, User, ...
  theme/        tokens.css, the only place colors and fonts are defined
  config/       strings.ts (all UI text), upload.ts (slot labels, file types, max size),
                company.ts (name length limit), routes.ts
  auth/         AuthProvider (session + pending OTP challenge), useAuth, RequireAuth
```

## Connecting the real backend

Screens import data only from `src/services/index.ts`.

- `auth.ts` and `company.ts` already call the backend through `http.ts`, which adds the bearer token,
  turns `{"detail": {"code", ...}}` and 422 errors into `ApiError`, and signs the user out on any 401.
- `analyses.ts` is still a mock. Replace its bodies with real calls that keep the same signatures, then
  delete `src/services/mock/`. No screen needs to change.
- snake_case from the backend is converted to camelCase inside the services; screens never see it.

Analysis and company IDs are opaque strings: the UI displays them as-is and never parses them.

## Pages

- `/register`, `/login`: create an account or sign in; both lead to `/verify`.
- `/verify`: enter the emailed 6-digit code. The pending challenge is kept in memory only, so a reload returns to `/login`.
- After login, every signed-in page shows only the terms of use and privacy policy modal (`PolicyConsentModal`,
  text in `strings.policy`) until the user accepts the current version. It cannot be closed; "لا أوافق" logs out.
  The version comes from `/auth/me` (`current_policy_version`) and is sent back as-is to `POST /auth/accept-policy`.
  Changing the text needs a new `CURRENT_POLICY_VERSION` in `backend/app/policy.py`.
- `/analysis/new`: two steps on one page. (1) The IPO readiness questions, pre-filled with the company's saved
  answers; "التالي" saves them with `PUT /profile` and opens step 2 only when the backend returns
  `profile_complete`. (2) The document upload, with "رجوع إلى الأسئلة". It lists only the pre-advisor documents
  that `GET /document-types` returns (each is the evidence of a scored requirement); the stage after the company
  hires its advisors is not uploaded here, it stays in the report as next steps.
- `/analysis/:id`: step progress while running, then the score, group scores, summary and links to the gaps and recommendations.
- `/result`, `/gaps`, `/recommendations`: one part of a completed analysis. Pick it with the selector or `?id=`; defaults to the latest completed.
  Results are shown in Arabic (`title_ar`, `gap_ar`, `recommendation_ar` from the API); the English is kept and shown
  only when the Arabic is missing. Texts that can be English carry `dir="auto"`.
- `/history`: all of the company's analyses.
- `/report` (sidebar «التقرير», after «التوصيات»): the report of the latest completed analysis, with the same analysis
  selector and `?id=` as `/result`, `/gaps` and `/recommendations` (one `ResultsPage`). In print only the report shows.
- «عرض التقرير» (`ReportButton`): at the end of `/result`, `/gaps`, `/recommendations` and of a completed `/analysis/:id`;
  hidden while an analysis is in progress or failed. It opens `/reports/:id`.
- `/reports/:id`: the readiness report (also printed / saved as PDF). Besides the score, gaps and recommendations it
  lists the next steps after the company hires its advisors (`next_steps`, the WITH_ADVISORS rows), each marked
  "غير مُقيَّم": not scored and not counted in the readiness score. A next step shows `title_ar` when the backend
  sends one, otherwise the stored (English) checklist text.
- `/profile`: company ID and name (read-only), email, logout. The readiness questions are no longer here: they are step 1 of `/analysis/new`.

## Mock behaviour

- Mock analyses are kept in memory and in `localStorage`, scoped to the real company ID from `/auth/me`.
- Analysis IDs are `AN-0001`, `AN-0002`, … in creation order.
- Step 1 (company type check) takes ~3 s, step 2 (file analysis) ~5 s.
- In development, every page shows a banner saying analyses are mock data, and the upload screen shows "محاكاة الرفض (للتجربة)" to make step 1 fail.
- To reset, clear the site's localStorage in the browser dev tools.
