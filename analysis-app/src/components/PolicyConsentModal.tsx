import { ShieldCheck } from 'lucide-react'
import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react'
import { useAuth } from '../auth/useAuth'
import { strings } from '../config/strings'
import { errorMessage } from '../utils/errors'
import { Button } from './Button'
import { PolicyContent } from './PolicyContent'

const t = strings.policy

const FOCUSABLE = 'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])'

/**
 * Terms of use and privacy policy, shown after login until the current version is accepted.
 * It cannot be dismissed: no close button, clicking outside does nothing, Escape does nothing,
 * and focus stays inside. "أوافق" records the consent in the backend; "لا أوافق" logs out
 * (RequireAuth then sends the user to /login).
 */
export function PolicyConsentModal() {
  const { acceptPolicy, signOut } = useAuth()
  const [busy, setBusy] = useState<'accept' | 'decline' | null>(null)
  const [error, setError] = useState<string | null>(null)
  const dialogRef = useRef<HTMLDivElement>(null)
  const titleId = useId()
  const textId = useId()

  useEffect(() => {
    dialogRef.current?.focus()
  }, [])

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === 'Escape') {
      event.preventDefault()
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

  async function handleAccept() {
    setBusy('accept')
    setError(null)
    try {
      await acceptPolicy()
      // On success the account says policyAccepted and RequireAuth replaces this modal with the app.
    } catch (err) {
      setError(`${t.acceptError} ${errorMessage(err)}`)
      setBusy(null)
    }
  }

  async function handleDecline() {
    setBusy('decline')
    setError(null)
    try {
      await signOut()
    } catch {
      // signOut clears the local session even when the backend call fails, so the user is still sent to /login.
      setError(t.declineError)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-heading/60 p-4">
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={textId}
        tabIndex={-1}
        onKeyDown={handleKeyDown}
        className="flex max-h-[90dvh] w-full max-w-2xl flex-col rounded-2xl border border-border bg-surface shadow-frosted outline-none"
      >
        <div className="flex shrink-0 items-center gap-3 border-b border-border px-6 py-4">
          <ShieldCheck aria-hidden className="size-6 shrink-0 text-primary" />
          <h2 id={titleId} className="text-lg font-semibold text-heading">
            {t.title}
          </h2>
        </div>

        {/* min-h-0 lets the text scroll inside the dialog, so the buttons below stay visible on every screen size. */}
        <div className="min-h-0 flex-1 overflow-y-auto px-6 py-5">
          <PolicyContent id={textId} />
        </div>

        <div className="flex shrink-0 flex-col gap-3 border-t border-border px-6 py-4">
          {error && (
            <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">
              {error}
            </p>
          )}
          <div className="flex flex-wrap gap-3">
            <Button onClick={handleAccept} loading={busy === 'accept'} disabled={busy !== null}>
              {t.accept}
            </Button>
            <Button variant="secondary" onClick={handleDecline} loading={busy === 'decline'} disabled={busy !== null}>
              {t.decline}
            </Button>
          </div>
        </div>
      </div>
    </div>
  )
}
