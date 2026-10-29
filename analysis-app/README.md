# Adrej frontend (analysis-app)

React + Vite + TypeScript + Tailwind CSS + React Router. Arabic, right-to-left UI.
The backend is not connected yet: all data comes from a mock layer in `src/services/`.

## Run

```bash
npm install
npm run dev      # http://localhost:5173 (any non-empty email/password logs in)
npm run build    # type-check + production build into dist/
npm run lint     # oxlint
```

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
  auth/         AuthProvider, useAuth, RequireAuth
```

## Connecting the real backend

Screens import data only from `src/services/index.ts`. Replace the bodies of
`src/services/auth.ts`, `src/services/company.ts` and `src/services/analyses.ts` with real
API calls that keep the same signatures and throw `ApiError` on failure, then delete
`src/services/mock/`. No screen needs to change.

Analysis and company IDs are opaque strings: the UI displays them as-is and never parses them.

## Pages

- `/analysis/new`: upload screen. Hidden until the company name is saved on `/profile`.
- `/analysis/:id`: step progress while running, then the score, group scores, summary and links to the gaps and recommendations.
- `/result`, `/gaps`, `/recommendations`: one part of a completed analysis. Pick it with the selector or `?id=`; defaults to the latest completed.
- `/history`: all of the company's analyses.
- `/profile`: company ID and name, account details, logout.

## Mock behaviour

- Data is kept in memory and in `localStorage`, so it survives reloads.
- Each signed-in email gets its own company (`CO-0001`, `CO-0002`, …), and only sees that company's analyses.
- Analysis IDs are `AN-0001`, `AN-0002`, … in creation order.
- Step 1 (company type check) takes ~3 s, step 2 (file analysis) ~5 s.
- In development, every page shows a "بيانات تجريبية" banner, and the upload screen shows "محاكاة الرفض (للتجربة)" to make step 1 fail.
- To reset, clear the site's localStorage in the browser dev tools.
