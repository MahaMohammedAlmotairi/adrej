import type { ReactNode } from 'react'
import { cn } from '../utils/cn'

export type BadgeTone = 'primary' | 'success' | 'warning' | 'danger' | 'muted'

const toneClasses: Record<BadgeTone, string> = {
  primary: 'bg-primary/10 text-primary',
  // Text in the badge tokens: success and warning themselves are below 4.5:1 on their tint (tokens.css).
  success: 'bg-success/10 text-badge-success',
  warning: 'bg-warning/10 text-badge-warning',
  danger: 'bg-danger/10 text-badge-danger',
  muted: 'bg-muted/10 text-muted',
}

export function Badge({ tone, children }: { tone: BadgeTone; children: ReactNode }) {
  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium',
        toneClasses[tone],
      )}
    >
      <span aria-hidden className="size-1.5 rounded-full bg-current" />
      {children}
    </span>
  )
}
