import { Languages } from 'lucide-react'
import { strings } from '../config/strings'
import { useLanguage } from '../i18n/useLanguage'
import { cn } from '../utils/cn'

/**
 * The interface switches (language). `onDark`: on a dark surface (the auth background photo, the landing hero), so
 * the buttons use light text.
 */
export function PreferenceToggles({ onDark = false, className }: { onDark?: boolean; className?: string }) {
  const [language, setLanguage] = useLanguage()
  const target = language === 'ar' ? 'en' : 'ar'
  const button = cn(
    'inline-flex h-9 items-center gap-1.5 rounded-lg px-2.5 text-sm font-medium focus-visible:outline-2',
    onDark
      ? 'text-on-primary hover:bg-on-primary/15 focus-visible:outline-on-primary'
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
    </div>
  )
}
