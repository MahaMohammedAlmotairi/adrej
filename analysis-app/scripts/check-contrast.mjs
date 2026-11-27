// WCAG 2.1 contrast of the theme's text/background pairs, light and dark (src/theme/tokens.css).
// Run: node scripts/check-contrast.mjs  (exit code 1 if a pair is below its minimum).
// Text needs 4.5:1 (AA, normal size); chart fills and focus rings 3:1 (non-text, WCAG 1.4.11).
// The colours are read from tokens.css, so the check follows any change there.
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
const light = block('@theme {')
const dark = { ...light, ...block(':root[data-theme="dark"] {') }

function hex(theme, name) {
  let v = theme[name]
  for (let i = 0; v?.startsWith('var(') && i < 5; i++) v = theme[v.slice(12, -1)] // var(--color-x)
  if (!/^#[0-9a-f]{6}$/i.test(v ?? '')) throw new Error(`--color-${name} is not a #rrggbb colour: ${v}`)
  return [1, 3, 5].map((i) => parseInt(v.slice(i, i + 2), 16))
}
const mix = (fg, bg, alpha) => fg.map((c, i) => c * alpha + bg[i] * (1 - alpha)) // fg at `alpha` over bg
const lum = (rgb) => {
  const [r, g, b] = rgb.map((c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4 })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05) }

// [label, text token, background token, tint alpha of the background over surface (or null), minimum]
const PAIRS = [
  ['body text', 'text', 'surface', null, 4.5],
  ['body text on page', 'text', 'page', null, 4.5],
  ['muted text', 'muted', 'surface', null, 4.5],
  ['muted text on page', 'muted', 'page', null, 4.5],
  ['heading', 'heading', 'surface', null, 4.5],
  ['link / primary text', 'primary', 'surface', null, 4.5],
  ['primary text on primary-soft', 'primary', 'primary-soft', null, 4.5],
  ['button text', 'on-primary', 'primary', null, 4.5],
  ['button text (hover)', 'on-primary', 'primary-hover', null, 4.5],
  ['error text', 'danger', 'surface', null, 4.5],
  ['sidebar text', 'sidebar-text', 'sidebar', null, 4.5],
  ['sidebar muted', 'sidebar-muted', 'sidebar', null, 4.5],
  ['sidebar brand', 'on-dark', 'sidebar', null, 4.5],
  // Step markers hold an icon (check / x): non-text, 3:1.
  ['step done (icon)', 'on-primary', 'success', null, 3],
  ['step failed (icon)', 'on-primary', 'danger', null, 3],
  // Badges: tone at 10% over the surface, text in the badge text colour.
  ['badge primary', 'primary', 'primary', 0.1, 4.5],
  ['badge success', 'badge-success', 'success', 0.1, 4.5],
  ['badge warning', 'badge-warning', 'warning', 0.1, 4.5],
  ['badge danger', 'badge-danger', 'danger', 0.1, 4.5],
  ['badge muted', 'muted', 'muted', 0.1, 4.5],
  // Status pills (dashboard, gaps list): Met / Partially Met / Not Met / Insufficient Evidence.
  ['pill Met', 'status-met-text', 'status-met', 0.1, 4.5],
  ['pill Partially Met', 'status-partial-text', 'status-partial', 0.15, 4.5],
  ['pill Not Met', 'status-notmet-text', 'status-notmet', 0.1, 4.5],
  ['pill Insufficient Evidence', 'status-insufficient-text', 'status-insufficient', 0.15, 4.5],
  // Chart fills (status bar, legend) against the surface: non-text, 3:1.
  ['chart Met', 'status-met', 'surface', null, 3],
  ['chart Partially Met', 'status-partial', 'surface', null, 3],
  ['chart Not Met', 'status-notmet', 'surface', null, 3],
  ['chart Insufficient Evidence', 'status-insufficient', 'surface', null, 3],
  ['chart bars / donut', 'primary', 'surface', null, 3],
  ['focus ring', 'primary', 'surface', null, 3],
]

// Known and NOT fixed (the contrast fix was limited to badge text): text-success / text-warning used as plain text
// (step state "مكتمل", upload status, notices). Reported as WARN, not counted as failures. Fix: give them text
// tokens like the badges.
const KNOWN = [
  ['success as text (outside badges)', 'success', 'surface', null, 4.5],
  ['warning as text (outside badges)', 'warning', 'surface', null, 4.5],
]

let failed = 0
for (const [name, theme] of [['light', light], ['dark', dark]]) {
  console.log(`\n${name}`)
  const surface = hex(theme, 'surface')
  for (const [label, fg, bg, alpha, min] of PAIRS) {
    const back = alpha === null ? hex(theme, bg) : mix(hex(theme, bg), surface, alpha)
    const r = ratio(hex(theme, fg), back)
    const ok = r >= min
    if (!ok) failed++
    console.log(`  ${ok ? 'PASS' : 'FAIL'} ${r.toFixed(2).padStart(5)}:1 (min ${min})  ${label}`)
  }
  for (const [label, fg, bg, , min] of KNOWN) {
    const r = ratio(hex(theme, fg), hex(theme, bg))
    console.log(`  ${r >= min ? 'PASS' : 'WARN'} ${r.toFixed(2).padStart(5)}:1 (min ${min})  ${label} [known, not fixed]`)
  }
}
// Heatmap cells (ReadinessDashboard.tsx): primary at (12 + share x 78)% x --heatmap-scale over the surface; the
// number is heatmap-dense above share 0.55, heading below. Worst cell over every share from 1% to 100%.
const scaleOf = (selector) => Number(/--heatmap-scale:\s*([\d.]+)/.exec(css.slice(css.indexOf(selector)))?.[1] ?? 1)
for (const [name, theme, scale, known] of [['light', light, 1, true], ['dark', dark, scaleOf(':root[data-theme="dark"] {'), false]]) {
  let worst = Infinity
  for (let i = 1; i <= 100; i++) {
    const share = i / 100
    const back = mix(hex(theme, 'primary'), hex(theme, 'surface'), (Math.round(12 + share * 78) / 100) * scale)
    worst = Math.min(worst, ratio(hex(theme, share > 0.55 ? 'heatmap-dense' : 'heading'), back))
  }
  const ok = worst >= 4.5
  if (!ok && !known) failed++
  console.log(`\n${name} heatmap: ${ok ? 'PASS' : known ? 'WARN' : 'FAIL'} worst cell ${worst.toFixed(2)}:1 (min 4.5)${known ? ' [known, not fixed: the light heatmap must match the server PDF]' : ''}`)
}

console.log(failed ? `\n${failed} pair(s) below the minimum` : '\nAll pairs pass')
process.exit(failed ? 1 : 0)
