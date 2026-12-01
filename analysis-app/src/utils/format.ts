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

/**
 * Formats 0–100 as a percentage, as the backend stores it: at most one decimal, no trailing ".0"
 * (80.9 -> "80.9%", 81 -> "81%"). The same format as the PDF and the report summary (backend format_number).
 * Render it through <Percent> (or a <bdi dir="ltr">) so RTL never reorders it.
 */
export function formatPercent(value: number): string {
  const fixed = value.toFixed(1)
  return `${fixed.endsWith('.0') ? fixed.slice(0, -2) : fixed}%`
}

/**
 * Wraps text in Unicode isolate marks (FSI…PDI), the plain-text equivalent of <bdi>.
 * Use it where markup isn't allowed, such as <option> labels.
 */
export function isolate(text: string): string {
  return `⁨${text}⁩`
}
