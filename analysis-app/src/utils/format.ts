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

const percentFormatter = perLocale((locale) => new Intl.NumberFormat(locale, { style: 'percent', maximumFractionDigits: 0 }))

/** Formats 0–100 as a percentage. Render it through <Percent> so RTL never reorders it. */
export function formatPercent(value: number): string {
  return percentFormatter().format(value / 100)
}

/**
 * Wraps text in Unicode isolate marks (FSI…PDI), the plain-text equivalent of <bdi>.
 * Use it where markup isn't allowed, such as <option> labels.
 */
export function isolate(text: string): string {
  return `⁨${text}⁩`
}
