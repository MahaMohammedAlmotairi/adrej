import { CheckCircle2 } from 'lucide-react'
import { useRef, useState, type ClipboardEvent, type FormEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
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

/** Errors after which this challenge is dead and the user must log in again. */
const TERMINAL_ERRORS: Partial<Record<ApiErrorCode, string>> = {
  too_many_attempts: strings.verify.tooManyAttempts,
  invalid_challenge: strings.verify.invalidChallenge,
  resend_limit_reached: strings.verify.resendLimitReached,
}

type Feedback = { tone: 'error' | 'success'; text: string } | null

export function VerifyPage() {
  const { challenge, verifyCode, resendCode, setResendAvailableAt, clearChallenge } = useAuth()
  const navigate = useNavigate()
  const authState = readAuthState(useLocation().state)
  const now = useNow()
  const inputRef = useRef<HTMLInputElement>(null)
  const [code, setCode] = useState('')
  const [verifying, setVerifying] = useState(false)
  const [resending, setResending] = useState(false)
  const [feedback, setFeedback] = useState<Feedback>(null)
  // Why the challenge ended, shown on /login.
  const [exitNotice, setExitNotice] = useState<string>()

  // The challenge only lives in memory: a reload or direct visit starts over at /login.
  if (!challenge) {
    return <Navigate to={ROUTES.login} replace state={{ from: authState.from, notice: exitNotice }} />
  }

  const secondsUntilResend = Math.max(0, Math.ceil((Date.parse(challenge.resendAvailableAt) - now) / 1000))

  function handleError(error: unknown) {
    if (error instanceof ApiError) {
      const terminal = TERMINAL_ERRORS[error.code]
      if (terminal) {
        // Clearing the challenge re-renders into the redirect above, carrying this notice.
        setExitNotice(terminal)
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
    try {
      await verifyCode(value)
      navigate(destinationFrom(authState), { replace: true })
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

  const sentText =
    challenge.purpose === 'register'
      ? strings.verify.sentRegister(challenge.maskedEmail)
      : strings.verify.sentLogin(challenge.maskedEmail)

  return (
    <AuthLayout title={strings.verify.title} subtitle={<bdi>{sentText}</bdi>}>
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
