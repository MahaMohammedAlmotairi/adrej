/**
 * The interface language: Arabic (default) or English. Plain module state, no React, so `strings` (config/strings.ts)
 * and non-component code can read it. useLanguage() (i18n/useLanguage.ts) re-renders the app when it changes.
 *
 * index.html sets <html lang dir> from the same localStorage key before the first paint, so there is no flash of
 * the wrong direction; this module keeps them in sync afterwards.
 */
export type Language = 'ar' | 'en'

export const LANGUAGES: readonly Language[] = ['ar', 'en']
export const DEFAULT_LANGUAGE: Language = 'ar'
/** Also read by the inline script in index.html: keep the two in sync. */
export const LANGUAGE_STORAGE_KEY = 'adrej.language'

const isLanguage = (value: unknown): value is Language => value === 'ar' || value === 'en'

// localStorage can be missing or throw (private mode, blocked storage, SSR in scripts/check-i18n.mjs).
function readStored(): Language {
  try {
    const stored = globalThis.localStorage?.getItem(LANGUAGE_STORAGE_KEY)
    return isLanguage(stored) ? stored : DEFAULT_LANGUAGE
  } catch {
    return DEFAULT_LANGUAGE
  }
}

let current: Language = readStored()
const listeners = new Set<() => void>()

export function getLanguage(): Language {
  return current
}

/** Text direction of a language. */
export const directionOf = (language: Language): 'rtl' | 'ltr' => (language === 'ar' ? 'rtl' : 'ltr')

/** Changes the language, remembers it, updates <html lang dir> and re-renders every subscriber. */
export function setLanguage(language: Language): void {
  if (!isLanguage(language) || language === current) return
  current = language
  try {
    globalThis.localStorage?.setItem(LANGUAGE_STORAGE_KEY, language)
  } catch {
    // Not remembered; it still applies for this visit.
  }
  if (typeof document !== 'undefined') {
    document.documentElement.lang = language
    document.documentElement.dir = directionOf(language)
  }
  listeners.forEach((listener) => listener())
}

export function subscribeLanguage(listener: () => void): () => void {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

/**
 * Picks the text for the current language from an API result that carries both: the Arabic when the interface is
 * Arabic (the English when the Arabic is missing, as for assessments saved before the Arabic output), the English
 * otherwise. `language` overrides the interface language (the on-screen report is always Arabic).
 */
export function pickText<T extends string | undefined>(
  arabic: string | undefined,
  english: T,
  language: Language = current,
): string | T {
  return language === 'ar' ? (arabic ?? english) : english
}
