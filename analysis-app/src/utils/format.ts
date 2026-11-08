import { DATE_LOCALE } from '../config/locale'

const dateFormatter = new Intl.DateTimeFormat(DATE_LOCALE, { dateStyle: 'medium', timeStyle: 'short' })

export function formatDate(iso: string): string {
  return dateFormatter.format(new Date(iso))
}

const percentFormatter = new Intl.NumberFormat(DATE_LOCALE, { style: 'percent', maximumFractionDigits: 0 })

/** Formats 0–100 as a percentage. Render it through <Percent> so RTL never reorders it. */
export function formatPercent(value: number): string {
  return percentFormatter.format(value / 100)
}

/**
 * Wraps text in Unicode isolate marks (FSI…PDI), the plain-text equivalent of <bdi>.
 * Use it where markup isn't allowed, such as <option> labels.
 */
export function isolate(text: string): string {
  return `⁨${text}⁩`
}
