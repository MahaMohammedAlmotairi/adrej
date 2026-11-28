/**
 * Light / dark theme. The colours are tokens in tokens.css; this module only sets <html data-theme>.
 *
 * Default: the system setting (prefers-color-scheme), followed live while the user has not chosen. Choosing with
 * the toggle stores the choice in localStorage. index.html applies the same logic before the first paint, so the
 * page never flashes in the wrong theme.
 */
export type Theme = 'light' | 'dark'

/** Also read by the inline script in index.html: keep the two in sync. */
export const THEME_STORAGE_KEY = 'adrej.theme'

const isTheme = (value: unknown): value is Theme => value === 'light' || value === 'dark'

const systemQuery = typeof window !== 'undefined' ? window.matchMedia?.('(prefers-color-scheme: dark)') : undefined
const systemTheme = (): Theme => (systemQuery?.matches ? 'dark' : 'light')

// localStorage can be missing or throw (private mode, blocked storage).
function readStored(): Theme | null {
  try {
    const stored = globalThis.localStorage?.getItem(THEME_STORAGE_KEY)
    return isTheme(stored) ? stored : null
  } catch {
    return null
  }
}

let chosen: Theme | null = readStored()
let current: Theme = chosen ?? systemTheme()
const listeners = new Set<() => void>()

function apply(theme: Theme) {
  current = theme
  if (typeof document !== 'undefined') document.documentElement.dataset.theme = theme
  listeners.forEach((listener) => listener())
}

// Follows the system while the user has not chosen.
systemQuery?.addEventListener('change', () => {
  if (chosen === null) apply(systemTheme())
})

export function getTheme(): Theme {
  return current
}

/** Applies a theme and remembers it as the user's choice. */
export function setTheme(theme: Theme): void {
  if (!isTheme(theme)) return
  chosen = theme
  try {
    globalThis.localStorage?.setItem(THEME_STORAGE_KEY, theme)
  } catch {
    // Not remembered; it still applies for this visit.
  }
  apply(theme)
}

export function subscribeTheme(listener: () => void): () => void {
  listeners.add(listener)
  return () => listeners.delete(listener)
}
