import { CheckCircle2, Clock } from 'lucide-react'
import { useRef, useState, type ClipboardEvent, type FormEvent } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { destinationFrom, readAuthState } from '../../auth/redirect'
import { useAuth } from '../../auth/useAuth'
import { Button } from '../../components/Button'
import { Input } from '../../components/Input'
import { ROUTES } from '../../config/routes'
import { strings } from '../../config/strings'
import { useNow } from '../../hooks/useNow'
import { AuthLayout } from '../../layouts/AuthLayout'
import { ApiError, type ApiErrorCode } from '../../services'
import { toWesternDigits } from '../../utils/digits'
import { errorMessage } from '../../utils/errors'

const CODE_LENGTH = 6

/** Errors after which this challenge is dead and the user must start over, worded per flow. */
// Getters: the messages are read when shown, in the current language (config/strings.ts, rule 1).
const TERMINAL_ERRORS: Partial<Record<ApiErrorCode, string>> = {
  get too_many_attempts() { return strings.verify.tooManyAttempts },
  get invalid_challenge() { return strings.verify.invalidChallenge },
  get resend_limit_reached() { return strings.verify.resendLimitReached },
}
const RESET_TERMINAL_ERRORS: Partial<Record<ApiErrorCode, string>> = {
  get too_many_attempts() { return strings.verify.resetTooManyAttempts },
  get invalid_challenge() { return strings.verify.resetInvalidChallenge },
  get resend_limit_reached() { return strings.verify.resetResendLimitReached },
}

type Feedback = { tone: 'error' | 'success'; text: string } | null

export function VerifyPage() {
  const { challenge, verifyCode, resendCode, setResendAvailableAt, clearChallenge } = useAuth()
  const authState = readAuthState(useLocation().state)
  const now = useNow()
  const inputRef = useRef<HTMLInputElement>(null)
  const [code, setCode] = useState('')
  const [verifying, setVerifying] = useState(false)
  const [resending, setResending] = useState(false)
  const [feedback, setFeedback] = useState<Feedback>(null)
  // Why the challenge ended, shown on /login.
  const [exitNotice, setExitNotice] = useState<string>()
  // Where the redirect below goes once the challenge is gone: the next step after success,
  // or back to the step that created it. Default covers reloads and direct visits.
  const [exitTarget, setExitTarget] = useState<string>(ROUTES.login)

  // The challenge only lives in memory: a reload or direct visit starts over.
  if (!challenge) {
    return <Navigate to={exitTarget} replace state={{ from: authState.from, notice: exitNotice, email: authState.email }} />
  }

  const secondsUntilResend = Math.max(0, Math.ceil((Date.parse(challenge.resendAvailableAt) - now) / 1000))
  // From the backend's expires_at, so the shown validity always matches the server.
  const secondsUntilExpiry = Math.max(0, Math.ceil((Date.parse(challenge.expiresAt) - now) / 1000))

  /** The step that created this challenge: where "change email" goes back to. */
  const previousStep = { register: ROUTES.register, login: ROUTES.login, reset: ROUTES.forgotPassword }[challenge.purpose]

  /** Ends this challenge and returns to `target`; the redirect above carries the email back. */
  function leaveTo(target: string) {
    setExitNotice(undefined)
    setExitTarget(target)
    clearChallenge()
  }

  function handleError(error: unknown) {
    if (error instanceof ApiError) {
      const isReset = challenge?.purpose === 'reset'
      const terminal = (isReset ? RESET_TERMINAL_ERRORS : TERMINAL_ERRORS)[error.code]
      if (terminal) {
        // Clearing the challenge re-renders into the redirect above, carrying this notice.
        setExitNotice(terminal)
        setExitTarget(isReset ? ROUTES.forgotPassword : ROUTES.login)
        clearChallenge()
        return
      }
      if (error.code === 'invalid_code') {
        setFeedback({ tone: 'error', text: strings.verify.invalidCode(error.extra.remainingAttempts ?? 0) })
        setCode('')
        inputRef.current?.focus()
        return
      }
      if (error.code === 'expired') {
        setFeedback({ tone: 'error', text: strings.verify.expired })
        return
      }
      if (error.code === 'resend_too_soon' && error.extra.resendAvailableAt) {
        setResendAvailableAt(error.extra.resendAvailableAt)
        setFeedback({ tone: 'error', text: strings.verify.resendTooSoon })
        return
      }
      if (error.code === 'email_send_failed') {
        setFeedback({ tone: 'error', text: strings.verify.emailSendFailed })
        return
      }
    }
    setFeedback({ tone: 'error', text: errorMessage(error) })
  }

  async function submit(value: string) {
    if (value.length !== CODE_LENGTH) {
      setFeedback({ tone: 'error', text: strings.verify.codeIncomplete })
      return
    }
    setVerifying(true)
    setFeedback(null)
    // Success clears the challenge, which re-renders into the redirect above; aim it first.
    setExitTarget(challenge?.purpose === 'reset' ? ROUTES.resetPassword : destinationFrom(authState))
    try {
      await verifyCode(value)
    } catch (error) {
      handleError(error)
      setVerifying(false)
    }
  }

  function changeCode(raw: string) {
    const next = toWesternDigits(raw).slice(0, CODE_LENGTH)
    setCode(next)
    // Submit as soon as the sixth digit arrives (typed, pasted, or autofilled).
    if (next.length === CODE_LENGTH && code.length !== CODE_LENGTH && !verifying) submit(next)
  }

  function handlePaste(event: ClipboardEvent<HTMLInputElement>) {
    // Clean the pasted text first: maxLength would otherwise cut "123 456" to "123 45".
    event.preventDefault()
    changeCode(event.clipboardData.getData('text'))
  }

  async function handleResend() {
    setResending(true)
    setFeedback(null)
    try {
      await resendCode()
      setCode('')
      setFeedback({ tone: 'success', text: strings.verify.resent })
      inputRef.current?.focus()
    } catch (error) {
      handleError(error)
    } finally {
      setResending(false)
    }
  }

  const sentText = {
    register: strings.verify.sentRegister,
    login: strings.verify.sentLogin,
    reset: strings.verify.sentReset,
  }[challenge.purpose](challenge.maskedEmail)

  return (
    <AuthLayout
      title={challenge.purpose === 'reset' ? strings.forgotPassword.title : strings.verify.title}
      subtitle={<bdi>{sentText}</bdi>}
      footer={
        <span className="flex flex-wrap items-center justify-center gap-x-4 gap-y-2">
          <button
            type="button"
            onClick={() => leaveTo(previousStep)}
            disabled={verifying}
            className="font-medium text-primary hover:underline disabled:opacity-50"
          >
            {strings.verify.changeEmail}
          </button>
          {challenge.purpose !== 'login' && (
            <button
              type="button"
              onClick={() => leaveTo(ROUTES.login)}
              disabled={verifying}
              className="font-medium text-primary hover:underline disabled:opacity-50"
            >
              {strings.verify.backToLogin}
            </button>
          )}
        </span>
      }
    >
      {challenge.purpose === 'reset' && (
        // Shown whether or not the email exists, so the screen doesn't reveal registered emails.
        <p role="status" className="mb-4 rounded-lg bg-primary-soft px-3 py-2 text-sm text-primary">
          {strings.forgotPassword.sentNotice}
        </p>
      )}
      <form
        onSubmit={(event: FormEvent) => {
          event.preventDefault()
          submit(code)
        }}
        noValidate
        className="flex flex-col gap-4"
      >
        <Input
          ref={inputRef}
          label={strings.verify.codeLabel}
          hint={strings.verify.codeHint}
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={CODE_LENGTH}
          dir="ltr"
          autoFocus
          value={code}
          onChange={(e) => changeCode(e.target.value)}
          onPaste={handlePaste}
          disabled={verifying}
          className="[&_input]:text-center [&_input]:text-lg [&_input]:tracking-[0.5em]"
        />
        <p className="-mt-2 flex items-center gap-1.5 text-xs text-muted">
          <Clock aria-hidden className="size-3.5" />
          {secondsUntilExpiry > 0 ? strings.verify.validFor(Math.ceil(secondsUntilExpiry / 60)) : strings.verify.expired}
        </p>
        {feedback && (
          <p
            role={feedback.tone === 'error' ? 'alert' : 'status'}
            className={
              feedback.tone === 'error'
                ? 'rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger'
                : 'flex items-center gap-2 rounded-lg bg-success/10 px-3 py-2 text-sm text-success'
            }
          >
            {feedback.tone === 'success' && <CheckCircle2 aria-hidden className="size-4" />}
            {feedback.text}
          </p>
        )}
        <Button type="submit" loading={verifying} className="w-full">
          {strings.verify.submit}
        </Button>
        <Button
          variant="ghost"
          onClick={handleResend}
          loading={resending}
          disabled={secondsUntilResend > 0 || verifying}
          className="w-full"
        >
          {secondsUntilResend > 0 ? strings.verify.resendIn(secondsUntilResend) : strings.verify.resend}
        </Button>
      </form>
    </AuthLayout>
  )
}
