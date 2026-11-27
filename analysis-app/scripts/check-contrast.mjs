// WCAG 2.1 contrast of the theme's colour pairs, in BOTH themes (src/theme/tokens.css).
// Run from analysis-app/: npm run check:contrast
// Text needs 4.5:1 (AA, normal size); icons, bars and focus rings 3:1 (non-text, WCAG 1.4.11).
// Every pair is checked in the light and the dark theme, each line names its theme, and there are no exemptions:
// the exit code is 1 if any pair in any theme is below its minimum. The colours are read from tokens.css and, for
// the on-screen report, from the --report-* blocks of src/pages/results/report.css.
import fs from 'node:fs'
import { fileURLToPath } from 'node:url'

const css = fs.readFileSync(fileURLToPath(new URL('../src/theme/tokens.css', import.meta.url)), 'utf8')

/** Custom properties of one block: @theme (light) or the :root[data-theme="dark"] block. */
function block(selector) {
  const start = css.indexOf(selector)
  if (start < 0) throw new Error(`no ${selector} block in tokens.css`)
  const body = css.slice(css.indexOf('{', start) + 1, css.indexOf('\n}', start))
  return Object.fromEntries([...body.matchAll(/--color-([\w-]+):\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]))
}
const reportCss = fs.readFileSync(fileURLToPath(new URL('../src/pages/results/report.css', import.meta.url)), 'utf8')

/** The report's --report-* variables of one block of report.css, keyed `report-<name>`. */
function reportBlock(selector) {
  const start = reportCss.indexOf(selector)
  if (start < 0) throw new Error(`no ${selector} block in report.css`)
  const body = reportCss.slice(reportCss.indexOf('{', start) + 1, reportCss.indexOf('}', start))
  return Object.fromEntries([...body.matchAll(/--report-([\w-]+):\s*([^;]+);/g)].map((m) => [`report-${m[1]}`, m[2].trim()]))
}
const THEMES = [
  ['light', { ...block('@theme {'), ...reportBlock('.adrej-report {') }],
  ['dark', { ...block('@theme {'), ...block(':root[data-theme="dark"] {'), ...reportBlock(':root[data-theme="dark"] .adrej-report {') }],
]

function hex(theme, name) {
  let v = theme[name]
  for (let i = 0; v?.startsWith('var(') && i < 5; i++) v = theme[v.slice(12, -1)] // var(--color-x)
  if (v === 'white') v = '#ffffff'
  if (/^#[0-9a-f]{3}$/i.test(v ?? '')) v = '#' + [...v.slice(1)].map((c) => c + c).join('')
  if (!/^#[0-9a-f]{6}$/i.test(v ?? '')) throw new Error(`--color-${name} is not a #rrggbb colour: ${v}`)
  return [1, 3, 5].map((i) => parseInt(v.slice(i, i + 2), 16))
}
const mix = (fg, bg, alpha) => fg.map((c, i) => c * alpha + bg[i] * (1 - alpha)) // fg at `alpha` over bg
const lum = (rgb) => {
  const [r, g, b] = rgb.map((c) => {
    c /= 255
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
const ratio = (a, b) => {
  const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p)
  return (x + 0.05) / (y + 0.05)
}

// [label, foreground token, background token, tint, minimum, foreground alpha]. A tint [alpha, under] is the
// background token at `alpha` over another token: bg-success/10 on a card is success at 10% over surface. A
// foreground alpha (text-on-dark/70) blends the text into its background.
const TEXT = 4.5
const NON_TEXT = 3
const PAIRS = [
  ['body text', 'text', 'surface', null, TEXT],
  ['body text on page', 'text', 'page', null, TEXT],
  ['muted text', 'muted', 'surface', null, TEXT],
  ['muted text on page', 'muted', 'page', null, TEXT],
  ['heading', 'heading', 'surface', null, TEXT],
  ['heading on page', 'heading', 'page', null, TEXT],
  ['link / primary text', 'primary', 'surface', null, TEXT],
  ['primary text on primary-soft', 'primary', 'primary-soft', null, TEXT],
  ['button text', 'on-primary', 'primary', null, TEXT],
  ['button text (hover)', 'on-primary', 'primary-hover', null, TEXT],
  ['sidebar text', 'sidebar-text', 'sidebar', null, TEXT],
  ['sidebar muted', 'sidebar-muted', 'sidebar', null, TEXT],
  ['sidebar brand', 'on-dark', 'sidebar', null, TEXT],
  ['sidebar item, hover', 'on-dark', 'sidebar-hover', null, TEXT],
  ['sidebar item, active', 'on-primary', 'primary', null, TEXT],
  ['sidebar group, active (primary 15%)', 'on-dark', 'primary', [0.15, 'sidebar'], TEXT],
  ['landing footer (on-dark 70%)', 'on-dark', 'sidebar', null, TEXT, 0.7],
  // The app header (its own background token).
  ['header title', 'heading', 'header', null, TEXT],
  ['header text (language / theme buttons)', 'text', 'header', null, TEXT],
  ['header button, hover (page)', 'text', 'page', null, TEXT],
  // success / warning / danger as plain text (step state «مكتمل», notices, field errors) and on their own tint.
  ['success text', 'success', 'surface', null, TEXT],
  ['success text on page', 'success', 'page', null, TEXT],
  ['success text on its tint (10%)', 'success', 'success', [0.1, 'surface'], TEXT],
  ['warning text', 'warning', 'surface', null, TEXT],
  ['warning text on page', 'warning', 'page', null, TEXT],
  ['warning text on its tint (10%)', 'warning', 'warning', [0.1, 'surface'], TEXT],
  ['danger text', 'danger', 'surface', null, TEXT],
  ['danger text on page', 'danger', 'page', null, TEXT],
  ['danger text on its tint (10%)', 'danger', 'danger', [0.1, 'surface'], TEXT],
  // Badges (Badge.tsx): the tone at 10% over the surface; success / warning / danger badges are the pairs above.
  ['badge primary', 'primary', 'primary', [0.1, 'surface'], TEXT],
  ['badge muted', 'muted', 'muted', [0.1, 'surface'], TEXT],
  // Status pills (gaps list): Met / Partially Met / Not Met / Insufficient Evidence.
  ['pill Met', 'status-met-text', 'status-met', [0.1, 'surface'], TEXT],
  ['pill Partially Met', 'status-partial-text', 'status-partial', [0.15, 'surface'], TEXT],
  ['pill Not Met', 'status-notmet-text', 'status-notmet', [0.1, 'surface'], TEXT],
  ['pill Insufficient Evidence', 'status-insufficient-text', 'status-insufficient', [0.15, 'surface'], TEXT],
  // Non-text: step markers hold an icon (check / x), status colours, axis bars, focus rings.
  ['step done (icon)', 'on-primary', 'success', null, NON_TEXT],
  ['step failed (icon)', 'on-primary', 'danger', null, NON_TEXT],
  ['status colour Met', 'status-met', 'surface', null, NON_TEXT],
  ['status colour Partially Met', 'status-partial', 'surface', null, NON_TEXT],
  ['status colour Not Met', 'status-notmet', 'surface', null, NON_TEXT],
  ['status colour Insufficient Evidence', 'status-insufficient', 'surface', null, NON_TEXT],
  ['axis bars on their track', 'primary', 'border', null, NON_TEXT],
  ['focus ring', 'primary', 'surface', null, NON_TEXT],
  // The on-screen report (report.css): text 4.5:1, the gauge and the axis bars 3:1.
  ["report text", 'report-text', 'report-bg', null, TEXT],
  ["report brand", 'report-brand', 'report-bg', null, TEXT],
  ["report monogram", 'report-on-accent', 'report-accent', null, TEXT],
  ["report muted (brand subtitle, section note)", 'report-muted', 'report-bg', null, TEXT],
  ["report document-type chip", 'report-chip-text', 'report-chip-bg', null, TEXT],
  ["report title", 'report-title', 'report-bg', null, TEXT],
  ["report lead", 'report-lead', 'report-bg', null, TEXT],
  ["report meta label", 'report-meta-label', 'report-panel-bg', null, TEXT],
  ["report meta value", 'report-text', 'report-panel-bg', null, TEXT],
  ["report section heading", 'report-heading', 'report-bg', null, TEXT],
  ["report gauge value", 'report-gauge-value', 'report-gauge-inner', null, TEXT],
  ["report gauge label", 'report-gauge-label', 'report-gauge-inner', null, TEXT],
  ["report level (medium)", 'report-level-text', 'report-level-bg', null, TEXT],
  ["report level low", 'report-level-low-text', 'report-level-low-bg', null, TEXT],
  ["report level high", 'report-level-high-text', 'report-level-high-bg', null, TEXT],
  ["report summary text", 'report-summary-text', 'report-bg', null, TEXT],
  ["report caution", 'report-caution', 'report-bg', null, TEXT],
  ["report KPI value", 'report-kpi-value', 'report-bg', null, TEXT],
  ["report KPI label", 'report-kpi-label', 'report-bg', null, TEXT],
  ["report axis name", 'report-text', 'report-bg', null, TEXT],
  ["report axis weight", 'report-bar-label', 'report-bg', null, TEXT],
  ["report axis value", 'report-bar-value', 'report-bg', null, TEXT],
  ["report count chip", 'report-count-text', 'report-count-bg', null, TEXT],
  ["report finding number", 'report-finding-number', 'report-bg', null, TEXT],
  ["report finding title", 'report-finding-title', 'report-bg', null, TEXT],
  ["report finding text", 'report-finding-text', 'report-bg', null, TEXT],
  ["report reference", 'report-reference', 'report-bg', null, TEXT],
  ["report recommendation title", 'report-finding-title', 'report-rec-bg', null, TEXT],
  ["report recommendation text", 'report-finding-text', 'report-rec-bg', null, TEXT],
  ["report recommendation reference", 'report-reference', 'report-rec-bg', null, TEXT],
  ["report next-step title", 'report-finding-title', 'report-next-bg', null, TEXT],
  ["report next-step reference", 'report-reference', 'report-next-bg', null, TEXT],
  ["report not-scored label", 'report-not-scored-text', 'report-next-bg', null, TEXT],
  ["report severity high", 'report-sev-high-text', 'report-sev-high-bg', null, TEXT],
  ["report severity medium", 'report-sev-medium-text', 'report-sev-medium-bg', null, TEXT],
  ["report severity low", 'report-sev-low-text', 'report-sev-low-bg', null, TEXT],
  ["report document item", 'report-text', 'report-doc-bg', null, TEXT],
  ["report file icon", 'report-file-icon-text', 'report-file-icon-bg', null, TEXT],
  ["report empty note", 'report-bar-label', 'report-bg', null, TEXT],
  ["report footer text", 'report-footer-text', 'report-bg', null, TEXT],
  ["report footer strong", 'report-footer-strong', 'report-bg', null, TEXT],
  ["report demo warning", 'report-warning-text', 'report-bg', null, TEXT],
  ["report footer brand", 'report-footer-brand', 'report-bg', null, TEXT],
  ["report gauge fill vs track", 'report-gauge-fill', 'report-gauge-track', null, NON_TEXT],
  ["report gauge fill vs card", 'report-gauge-fill', 'report-gauge-card', null, NON_TEXT],
  ["report bar fill (start) vs track", 'report-bar-fill-from', 'report-bar-track', null, NON_TEXT],
  ["report bar fill (end) vs track", 'report-bar-fill-to', 'report-bar-track', null, NON_TEXT],
]

let failed = 0
for (const [label, fg, bg, tint, min, fgAlpha = 1] of PAIRS) {
  for (const [name, theme] of THEMES) {
    const back = tint ? mix(hex(theme, bg), hex(theme, tint[1]), tint[0]) : hex(theme, bg)
    const r = ratio(mix(hex(theme, fg), back, fgAlpha), back)
    const ok = r >= min
    if (!ok) failed++
    console.log(`${ok ? 'PASS' : 'FAIL'} ${name.padEnd(5)} ${r.toFixed(2).padStart(5)}:1 (min ${min})  ${label}`)
  }
}
const total = PAIRS.length * THEMES.length
console.log(failed ? `\n${failed} of ${total} checks below the minimum` : `\nAll ${total} checks pass (${PAIRS.length} pairs, light and dark)`)
process.exit(failed ? 1 : 0)
