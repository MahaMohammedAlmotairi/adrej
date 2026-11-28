import { ShieldCheck, X } from 'lucide-react'
import { useEffect, useId, useRef, type KeyboardEvent } from 'react'
import { strings } from '../config/strings'
import { Button } from './Button'
import { PolicyContent } from './PolicyContent'

const FOCUSABLE = 'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])'

/**
 * The terms of use and privacy policy, read-only (opened from the profile page). Same text as the consent modal
 * (PolicyContent), in the current interface language, but with no accept or decline: it closes with the close
 * buttons, Escape, or a click outside. Focus stays inside while it is open and returns to the opener on close.
 */
export function PolicyViewModal({ onClose }: { onClose: () => void }) {
  const dialogRef = useRef<HTMLDivElement>(null)
  const titleId = useId()

  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null
    dialogRef.current?.focus()
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = overflow
      opener?.focus()
    }
  }, [])

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === 'Escape') {
      event.preventDefault()
      onClose()
      return
    }
    if (event.key !== 'Tab' || !dialogRef.current) return
    const focusable = [...dialogRef.current.querySelectorAll<HTMLElement>(FOCUSABLE)]
    if (focusable.length === 0) return
    const first = focusable[0]
    const last = focusable[focusable.length - 1]
    const active = document.activeElement
    if (event.shiftKey && (active === first || active === dialogRef.current)) {
      event.preventDefault()
      last.focus()
    } else if (!event.shiftKey && active === last) {
      event.preventDefault()
      first.focus()
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-heading/60 p-4"
      onMouseDown={(event) => {
        // A click on the backdrop (outside the dialog) closes it.
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        onKeyDown={handleKeyDown}
        className="flex max-h-[90dvh] w-full max-w-2xl flex-col rounded-2xl border border-border bg-surface shadow-frosted outline-none"
      >
        <div className="flex shrink-0 items-center gap-3 border-b border-border px-6 py-4">
          <ShieldCheck aria-hidden className="size-6 shrink-0 text-primary" />
          <h2 id={titleId} className="flex-1 text-lg font-semibold text-heading">
            {strings.policy.title}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label={strings.policy.close}
            title={strings.policy.close}
            className="rounded-lg p-1.5 text-muted transition-colors hover:bg-primary/10 hover:text-heading focus-visible:outline-2 focus-visible:outline-primary"
          >
            <X aria-hidden className="size-5" />
          </button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto px-6 py-5">
          <PolicyContent />
        </div>

        <div className="flex shrink-0 border-t border-border px-6 py-4">
          <Button variant="secondary" onClick={onClose}>
            {strings.policy.close}
          </Button>
        </div>
      </div>
    </div>
  )
}
