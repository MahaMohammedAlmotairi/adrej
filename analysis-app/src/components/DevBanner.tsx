import { FlaskConical } from 'lucide-react'
import { strings } from '../config/strings'

/** Development-only notice that data comes from the mock services. */
export function DevBanner() {
  if (!import.meta.env.DEV) return null
  return (
    <div
      role="note"
      className="flex items-center justify-center gap-2 bg-warning/10 px-4 py-1.5 text-xs font-medium text-warning"
    >
      <FlaskConical aria-hidden className="size-3.5" />
      {strings.devBanner}
    </div>
  )
}
