import { useSyncExternalStore } from 'react'
import { getLanguage, setLanguage, subscribeLanguage, type Language } from './language'

/** The current interface language; the component re-renders when it changes. */
export function useLanguage(): [Language, (language: Language) => void] {
  const language = useSyncExternalStore(subscribeLanguage, getLanguage, getLanguage)
  return [language, setLanguage]
}
