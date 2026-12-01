import { currentLocale } from '../config/locale'

/** One formatter per locale, created on first use: the locale follows the interface language. */
function perLocale<T>(make: (locale: string) => T): () => T {
  const cache = new Map<string, T>()
  return () => {
    const locale = currentLocale()
    if (!cache.has(locale)) cache.set(locale, make(locale))
    return cache.get(locale)!
  }
}

const dateFormatter = perLocale((locale) => new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' }))

export function formatDate(iso: string): string {
  return dateFormatter().format(new Date(iso))
}

// No rounding here: the backend sends scores already rounded to whole numbers (app/services/scoring.py), and a
// value is shown as it is received. The 'percent' unit takes 0–100 as is (no division by 100, so no float error).
const percentFormatter = perLocale(
  (locale) => new Intl.NumberFormat(locale, { style: 'unit', unit: 'percent', maximumFractionDigits: 20 }),
)

/** Formats 0–100 as a percentage, as received. Render it through <Percent> so RTL never reorders it. */
export function formatPercent(value: number): string {
  return percentFormatter().format(value)
}

/**
 * Wraps text in Unicode isolate marks (FSI…PDI), the plain-text equivalent of <bdi>.
 * Use it where markup isn't allowed, such as <option> labels.
 */
export function isolate(text: string): string {
  return `⁨${text}⁩`
}
