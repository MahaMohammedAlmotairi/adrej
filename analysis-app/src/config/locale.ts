import { getLanguage, type Language } from '../i18n/language'

/**
 * The Intl locale of each interface language. Arabic: Gregorian calendar and Latin digits (as before the English
 * interface). English: British order (27 Nov 2026), unambiguous for Saudi users.
 */
export const LOCALES: Record<Language, string> = {
  ar: 'ar-SA-u-ca-gregory-nu-latn',
  en: 'en-GB',
}

/** The locale of the current language, read at call time (never keep it in a module constant). */
export const currentLocale = (): string => LOCALES[getLanguage()]
