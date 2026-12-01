# Adrej frontend (analysis-app)

React + Vite + TypeScript + Tailwind CSS + React Router. Arabic (default, right-to-left) and English (left-to-right),
light and dark themes: see [Languages and themes](#languages-and-themes).
Every screen uses the real FastAPI backend: sign-up and login (email + one-time code), the readiness
questions, document upload, analyses, results and the report. There is no mock data.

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
npm run check:i18n      # the language switch, module-level string references, Arabic text left in the code
npm run check:contrast  # WCAG AA contrast of the theme colours, light and dark
```

The dev server proxies `/api/*` to `http://127.0.0.1:8000` (prefix stripped), so no CORS setup is needed.
Set `API_PROXY_TARGET` to proxy to another port, or `VITE_API_BASE_URL` (see `.env.example`) to call a backend directly.

## Structure

```
src/
  components/   shared UI pieces (Button, Input, FileUploadSlot, Tabs, ...)
  layouts/      AppLayout (top header with the ☰ toggle, sidebar + content)
  assets/fonts/ IBM Plex Sans Arabic (Regular 400, Medium 500, SemiBold 600), self-hosted (no CDN), SIL OFL
  pages/        one folder per screen
  services/     API functions, all calling the backend
  types/        Analysis, User, ...
  theme/        tokens.css, the only place colors and fonts are defined (light and dark); theme.ts, useTheme.ts
  i18n/         language.ts (current language, pickText), useLanguage.ts, LanguageRoot.tsx, i18n.check.ts
  config/       strings.ts (all UI text: Arabic table + the `strings` proxy), strings.en.ts (English table),
                locale.ts (Intl locale per language), upload.ts (slot labels, file types, max size),
                company.ts (name length limit), routes.ts
scripts/        check-i18n.mjs, check-contrast.mjs (Node, no extra dependency)
  auth/         AuthProvider (session + pending OTP challenge), useAuth, RequireAuth
```

## Connecting the real backend

Screens import data only from `src/services/index.ts`.

- Every service (`auth.ts`, `company.ts`, `documentTypes.ts`, `analyses.ts`) calls the backend through `http.ts`,
  which adds the bearer token, sends JSON or `FormData` (uploads), turns `{"detail": {"code", ...}}` and 422 errors
  into `ApiError`, and signs the user out on any 401.
- snake_case from the backend is converted to camelCase inside the services; screens never see it.

Analysis and company IDs are opaque strings: the UI displays them as-is and never parses them.

## Pages

- `/`: the landing page. `/dashboard`: the home page after login.
- `/forgot-password`, `/reset-password`: reset a forgotten password with an emailed code.
- `/register`, `/login`: create an account or sign in; both lead to `/verify`.
- `/verify`: enter the emailed 6-digit code. The pending challenge is kept in memory only, so a reload returns to `/login`.
- After login, every signed-in page shows only the terms of use and privacy policy modal (`PolicyConsentModal`,
  text in `strings.policy`) until the user accepts the current version. It cannot be closed; "لا أوافق" logs out.
  The version comes from `/auth/me` (`current_policy_version`) and is sent back as-is to `POST /auth/accept-policy`,
  with the current interface language (`language`, "ar" or "en"). Changing the text in EITHER language
  (`strings.ts` or `strings.en.ts`) needs a new `CURRENT_POLICY_VERSION` in `backend/app/policy.py`, and both
  languages must say the same thing. The text is rendered by `PolicyContent` (numbered items are real ordered
  lists: Arabic-Indic numbers in Arabic, decimal in English; the OpenAI link at the end of section 3); the text
  scrolls inside the modal and the buttons stay visible.
- The profile page shows the accepted policy: acceptance date, version and language, and «عرض السياسة», which opens
  `PolicyViewModal`: the same `PolicyContent` in the current language, read-only (no accept/decline), closed by
  the close buttons, Escape or a click outside.
- `/analysis/new`: two steps on one page. (1) The IPO readiness questions, pre-filled with the company's saved
  answers; "التالي" saves them with `PUT /profile` and opens step 2 only when the backend returns
  `profile_complete`. (2) The document upload, with "رجوع إلى الأسئلة". It lists only the pre-advisor documents
  that `GET /document-types` returns (each is the evidence of a scored requirement); the stage after the company
  hires its advisors is not uploaded here, it stays in the report as next steps.
- `/analysis/:id`: step progress while running, then the score and axes (as on `/result`) and links to the gaps and recommendations.
- `/result`, `/gaps`, `/recommendations`: one part of a completed analysis. Pick it with the selector or `?id=`; defaults to the latest completed.
  - `/result`: the score (whole percent), the readiness level with the critical-item warning, and one progress
    bar per axis with its score and weight (`ResultView`).
  - `/gaps`: one card per gap (`components/Card`, as on `/recommendations`) under axis headings (number, short
    title, severity, status) with filters for severity, axis and status. A card opens (button with `aria-expanded`) to each article: its verdict badge and note, the regulation
    text as a quote, the evidence from the company's document with file and page when the quote was found, and
    "requirement ID · reference". The short title comes from the API (`short_title`).
  - `/recommendations`: one card per recommendation with the same filters and count as `/gaps`. A recommendation
    has no severity, axis or status of its own: they are those of the result it is built from (same checklist_id,
    `toRecommendations` in `services/analyses.ts`). The filter bar is `pages/results/ResultFilters.tsx` and the
    filtering `pages/results/useResultFilters.ts`, shared by both pages; each filter offers only the values present,
    a number stays the item's place in the full list, and nothing matching shows a message. The filters start at
    «الكل» again when another analysis is chosen (`ResultsPage` keys the view by the analysis ID).
  - Typography (`pages/results/results.css`): three sizes (heading 20px, row title 16px, body 15px / 1.8),
    paragraphs at most 70ch, right-aligned, tabular figures, numbers in `<bdi dir="ltr">` (so "35%" not "%35").
  Results are shown in the interface language with `pickText()`: in Arabic `title_ar`, `gap_ar`,
  `recommendation_ar`, `text_ar`, `note_ar` from the API (the English when the Arabic is missing), in English the
  API's English. Texts that can be in either language carry `dir="auto"`.
- `/history`: all of the company's analyses.
- `/report` (sidebar «التقرير», after «التوصيات»): the report of the latest completed analysis, with the same analysis
  selector and `?id=` as `/result`, `/gaps` and `/recommendations` (one `ResultsPage`).
- «عرض التقرير» (`ReportButton`): at the end of `/result`, `/gaps`, `/recommendations` and of a completed `/analysis/:id`;
  hidden while an analysis is in progress or failed. It opens `/reports/:id`.
- `/reports/:id`: the readiness report. «تنزيل التقرير (PDF)» downloads the PDF made on the server
  (`downloadReportPdf`, `GET /assessments/{id}/report.pdf`, file name from `Content-Disposition`); there is no
  print option. Besides the score, gaps and recommendations it
  lists the next steps after the company hires its advisors (`next_steps`, the WITH_ADVISORS rows), each marked
  "غير مُقيَّم": not scored and not counted in the readiness score. A next step shows `title_ar` when the backend
  sends one, otherwise the stored (English) checklist text.
- `/profile`: company ID and name (read-only), email, logout. The readiness questions are no longer here: they are step 1 of `/analysis/new`.
- `/settings`: removed (2026-11-27). An old link redirects to the home page (`/dashboard`).
- Sidebar: the ☰ button in the top header (always visible, `aria-expanded`) opens and closes it. Desktop: the
  content takes the full width when it is closed, and the last state is kept in localStorage (`adrej.sidebarOpen`).
  Below 768px it starts closed and overlays the content with a dimmed backdrop; a click outside, Esc or choosing a
  link closes it. The header and sidebar are never printed.

## How an analysis runs

`createAnalysis` in `src/services/analyses.ts`:

1. Refuses to start while the company's latest analysis is still `in_progress`.
2. Deletes the company's current documents, so the result reflects exactly the files on the screen. Past
   analyses keep their own list of documents (`documents` in `GET /assessments/{id}`).
3. Uploads the chosen files, one `POST /companies/{id}/documents` per document type.
4. Starts the analysis with `POST /assessments`. It answers at once with `in_progress`, and the backend
   evaluates in the background.

`/analysis/:id` then polls `GET /assessments/{id}` every second until the status is `completed` or `failed`.

## Languages and themes

Added 2026-11-27 (branch `feature/i18n-dark-mode`). UI only: the analysis, the prompts, the backend and the server
PDF are unchanged.

### Language (Arabic / English)

- Default Arabic. The choice is kept in `localStorage` (`adrej.language`) and restored on the next visit.
- `<html lang dir>` is set before the first paint by the inline script in `index.html`, then by `setLanguage()`
  (`i18n/language.ts`). Layout uses logical properties (`ms-`, `ps-`, `start-`, `text-start`) and `ltr:`/`rtl:`
  variants, so it mirrors by itself; the sidebar sits at the start edge.
- Dates and numbers: `config/locale.ts`. Arabic `ar-SA-u-ca-gregory-nu-latn` (Gregorian, Latin digits, as before);
  English `en-GB` (27 Nov 2026). Formatters are created per locale at call time (`utils/format.ts`).
- The switch is in the app header, on the auth pages and on the landing page (`components/PreferenceToggles.tsx`).

How it works (in simple terms): `ar` (in `config/strings.ts`) and `en` (`config/strings.en.ts`) are two tables with
the same keys. `strings` is not a table: it is a JavaScript Proxy that looks a key up in the table of the current
language at the moment the key is read. Nested objects are proxies too, so `const t = strings.questions` at the top
of a file still follows the language. When the language changes, `LanguageRoot` (`main.tsx`) re-renders the whole
app without remounting it, so typed input and loaded data are kept.

Why this design (option b) instead of `useI18n()` in every component (option a): about 41 files read `strings`;
with the proxy they did not change (8 files changed, for references read at load time), so there are far fewer
merge conflicts with the other branches. The cost: the mechanism must be understood (comment at the top of
`strings.ts`) and two rules must be followed.

Rules:
1. Never copy a string from `strings` into state, a module constant computed once, or stored data: it keeps the
   language it had. Read it at render time, or use a getter (`get label() { return strings.nav.home }`).
   `npm run check:i18n` fails on a module-level read that is not an alias of an object or a function.
2. The switch relies on the whole tree re-rendering: adding `React.memo` or enabling the React Compiler requires
   revisiting the i18n approach first.

Adding a translated string:
1. Add the key to `ar` in `config/strings.ts` (Arabic) in the right section.
2. Add the same key to `en` in `config/strings.en.ts`. The build fails until both tables have it.
   Texts with numbers are functions: `count: (n: number) => ...` in both tables, each with its own plural rules.
3. Use it in the component: `{strings.section.key}`, read during render.
4. Regulatory terms: use the official English from `backend/data/arabic_glossary.json`; a term that is not there
   goes on the review list below.
5. Run `npm run build`, `npm run lint` and `npm run check:i18n`.

Data from the API: results carry English and Arabic; screens pick with `pickText(arabic, english)`. Document type
names come in Arabic only, so the English names are in `strings.documentTypes` by code (`documentTypeText()`); a
new code without an English name shows the Arabic. Short titles (`short_title`) are Arabic only: the English
interface uses the first 8 words of the English regulation text and "…", the backend's own fallback rule.

The on-screen report (`ReportPage`) follows the interface language (2026-12-01), like the server PDF, which it
downloads with `?lang=` set to the interface language: each fixed text is written in both languages in
`ReportPage.tsx` (`t('عربي', 'English')`), the results come through `pickText`, and the summary is `summary` or
`summary_en`. In English it is left to right (`dir="ltr"`, mirrored rules at the end of `report.css`). Its colours follow
the theme (decided 2026-11-27): `report.css` uses `--report-*` variables, the light values being the report's
original colours and the dark ones (in `@media screen` only) matching the dark UI (the sheet is a card on the
page). Eight light text colours that were below 4.5:1 (muted labels, axis weights, references, gap numbers, the
"medium" pill text) were darkened by the least amount needed, same hue (2026-11-27), so the screen can differ
slightly from the PDF for those texts. Print always uses the light values. The downloaded PDF is made on the server with its own CSS
(`backend/app/services/report_pdf.py`) and is always light; a line under the download button says so. Its dates use
the app's Arabic locale (`LOCALES.ar`: Gregorian, Latin digits), as the analysis selector above it. Only the frame
around the report (title, download button, the PDF note, error) is translated.

Terms to review (not found in `arabic_glossary.json`; chosen, not official): Capital Market Authority (the glossary
has only "Authority"), IPO / initial public offering (glossary: public offer), Limited Liability Company,
commercial registration, shareholders register, corporate governance manual, committee charters,
working capital statement, auditor's reports, Saudi Central Bank, Communications, Space and Technology Commission,
constitutional documents (المستندات النظامية), disclosure and trading policies, article verdicts (Met / Partially
met / Not met / Not mentioned in the document / Not shown in the uploaded pages), Pending evaluation. The four axes
are Adrej's own names, not CMA terms: Eligibility, Constitutional Documents and Governance, Post-Listing Readiness,
Readiness to Engage Advisors. Decided after review (2026-11-27): "Expected market capitalization (SAR)", "Public
float (%)" as the label (the description still explains it), and the glossary's "material structural changes"
for إعادة الهيكلة الجوهرية. Status names are the backend's: Met, Partially Met, Not Met, Insufficient Evidence,
Not Applicable.

Privacy policy: the Arabic and English texts say the same thing and share one `CURRENT_POLICY_VERSION` (decided
2026-11-28; TODO(policy-english) resolved). A change to either needs a new version; each acceptance records its
language.

### Theme (light / dark)

- Every colour is a token in `theme/tokens.css`: light values in `@theme`, dark values in
  `:root[data-theme="dark"]`. The on-screen report has its own `--report-*` variables in
  `pages/results/report.css`, light and dark.
- Default: the system setting (`prefers-color-scheme`), followed live until the user chooses; the choice is kept in
  `localStorage` (`adrej.theme`). The inline script in `index.html` sets `data-theme` before the first paint, so
  there is no flash of the wrong theme.
- In dark, `primary` is a light blue (links and text), so `on-primary` (text on primary buttons) is dark;
  `on-dark` stays white for the surfaces that are dark in both themes (sidebar, landing hero and footer).
- Dark elevation by lightness (shadows barely show on dark): `page` is the darkest layer, then `header` (own token,
  with `header-border` under it), `surface` (cards, with their `border`) and the navy `sidebar`, each a visible
  step lighter (1.14-1.24:1 against the page), with soft borders (1.4-1.7:1). The sidebar's inner edge is a 1px
  inset shadow in `sidebar-edge` (`ltr:`/`rtl:` in Sidebar.tsx), not a border, so it takes no width. In light the
  new tokens keep the old values (`header` = white, `header-border` = the usual border, `sidebar-edge` = the
  sidebar's own colour), so light mode is unchanged.
- Contrast: `npm run check:contrast` checks every pair in BOTH themes, with no exemptions, and exits with 1 if any
  is below its minimum: text 4.5:1 (body, muted, headings, links, buttons, sidebar, success / warning / danger as
  plain text, on the page background and on their own tint, badges, the status pills Met / Partially Met / Not Met
  / Insufficient Evidence) and 3:1 for non-text (step icons, status colours, axis bars, focus ring). In light,
  success / warning / danger are #166534 / #92400e / #b91c1c (were #16a34a / #d97706 / #dc2626: 3.3, 3.2 and, on
  the danger tint, 4.1:1), so badges use them directly. Add a pair to the script for any new colour combination.
