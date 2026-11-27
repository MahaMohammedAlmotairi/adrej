import { Languages, Moon, Sun } from 'lucide-react'
import { strings } from '../config/strings'
import { useLanguage } from '../i18n/useLanguage'
import { useTheme } from '../theme/useTheme'
import { cn } from '../utils/cn'

/**
 * The language and theme switches, side by side. `onDark`: on a surface that stays dark in both themes (the auth
 * background photo, the landing hero), so the buttons use light text.
 */
export function PreferenceToggles({ onDark = false, className }: { onDark?: boolean; className?: string }) {
  const [language, setLanguage] = useLanguage()
  const [theme, setTheme] = useTheme()
  const target = language === 'ar' ? 'en' : 'ar'
  const button = cn(
    'inline-flex h-9 items-center gap-1.5 rounded-lg px-2.5 text-sm font-medium focus-visible:outline-2',
    onDark
      ? 'text-on-dark hover:bg-on-dark/15 focus-visible:outline-on-dark'
      : 'text-text hover:bg-page focus-visible:outline-primary',
  )

  return (
    <div className={cn('flex items-center gap-1', className)}>
      <button
        type="button"
        onClick={() => setLanguage(target)}
        aria-label={strings.preferences.switchLanguageLabel}
        className={button}
      >
        <Languages aria-hidden className="size-4" />
        {/* The name of the language it switches to, written in that language. */}
        <span lang={target}>{strings.preferences.switchLanguage}</span>
      </button>
      <button
        type="button"
        onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
        aria-label={theme === 'dark' ? strings.preferences.lightMode : strings.preferences.darkMode}
        title={theme === 'dark' ? strings.preferences.lightMode : strings.preferences.darkMode}
        className={button}
      >
        {theme === 'dark' ? <Sun aria-hidden className="size-4" /> : <Moon aria-hidden className="size-4" />}
      </button>
    </div>
  )
}
