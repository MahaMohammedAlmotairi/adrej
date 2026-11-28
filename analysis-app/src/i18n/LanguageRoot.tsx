import { useEffect, type ReactNode } from 'react'
import { strings } from '../config/strings'
import { useLanguage } from './useLanguage'

/**
 * Re-renders the whole app, WITHOUT remounting it, when the language changes. main.tsx passes a function that
 * creates <App />, so a new element is created on every render here and every component reads `strings` again,
 * keeping its state (form input, loaded data). See the comment at the top of config/strings.ts.
 */
export function LanguageRoot({ render }: { render: () => ReactNode }) {
  const [language] = useLanguage()
  useEffect(() => {
    document.title = strings.appName
  }, [language])
  return render()
}
