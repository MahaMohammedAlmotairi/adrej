import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { readAuthState } from '../../auth/redirect'
import { useAuth } from '../../auth/useAuth'
import { Button } from '../../components/Button'
import { Input } from '../../components/Input'
import { LoadingState } from '../../components/LoadingState'
import { ROUTES } from '../../config/routes'
import { strings } from '../../config/strings'
import { AuthLayout } from '../../layouts/AuthLayout'
import { ApiError } from '../../services'
import { errorMessage } from '../../utils/errors'

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

/** Step 1 of password reset: ask for the email, then continue to the shared /verify code screen. */
export function ForgotPasswordPage() {
  const { account, status, startPasswordReset } = useAuth()
  const navigate = useNavigate()
  const { notice, email: previousEmail } = readAuthState(useLocation().state)
  const [email, setEmail] = useState(previousEmail ?? '')
  const [emailError, setEmailError] = useState<string>()
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  if (status === 'loading') return <LoadingState />
  if (account) return <Navigate to={ROUTES.home} replace />

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const trimmed = email.trim()
    const error = !trimmed
      ? strings.register.emailRequired
      : !EMAIL_PATTERN.test(trimmed)
        ? strings.register.emailInvalid
        : undefined
    setEmailError(error)
    setFormError(null)
    if (error) return

    setSubmitting(true)
    try {
      await startPasswordReset(trimmed)
      navigate(ROUTES.verify, { state: { email: trimmed } })
    } catch (err) {
      if (err instanceof ApiError && err.extra.fieldErrors?.email) setEmailError(err.extra.fieldErrors.email)
      else setFormError(errorMessage(err))
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title={strings.forgotPassword.title}
      subtitle={strings.forgotPassword.subtitle}
      footer={
        <Link to={ROUTES.login} className="font-medium text-primary hover:underline">
          {strings.forgotPassword.backToLogin}
        </Link>
      }
    >
      <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4">
        {notice && (
          <p role="status" className="rounded-lg bg-warning/10 px-3 py-2 text-sm text-warning">
            {notice}
          </p>
        )}
        <Input
          label={strings.forgotPassword.email}
          type="email"
          autoComplete="email"
          dir="ltr"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          error={emailError}
        />
        {formError && (
          <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">
            {formError}
          </p>
        )}
        <Button type="submit" loading={submitting} className="w-full">
          {strings.forgotPassword.submit}
        </Button>
      </form>
    </AuthLayout>
  )
}
