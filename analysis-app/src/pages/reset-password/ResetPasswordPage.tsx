import { useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { useAuth } from '../../auth/useAuth'
import { Button } from '../../components/Button'
import { Input } from '../../components/Input'
import { ROUTES } from '../../config/routes'
import { strings } from '../../config/strings'
import { AuthLayout } from '../../layouts/AuthLayout'
import { ApiError } from '../../services'
import { errorMessage } from '../../utils/errors'
import { confirmPasswordError, passwordError } from '../../utils/passwordRules'

interface FieldErrors {
  newPassword?: string
  confirmPassword?: string
}

/** Last step of password reset. Needs the reset token from the code step, held in memory only. */
export function ResetPasswordPage() {
  const { resetToken, completePasswordReset } = useAuth()
  const navigate = useNavigate()
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [tokenExpired, setTokenExpired] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  // Success also clears the token; while submitting, let the navigation to home win.
  if (!resetToken && !submitting) return <Navigate to={ROUTES.forgotPassword} replace />

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const errors: FieldErrors = {
      newPassword: passwordError(newPassword),
      confirmPassword: confirmPasswordError(newPassword, confirmPassword),
    }
    setFieldErrors(errors)
    setFormError(null)
    if (errors.newPassword || errors.confirmPassword) return

    setSubmitting(true)
    try {
      await completePasswordReset(newPassword)
      navigate(ROUTES.home, { replace: true, state: { notice: strings.resetPassword.success } })
    } catch (error) {
      if (error instanceof ApiError && error.code === 'invalid_reset_token') setTokenExpired(true)
      else if (error instanceof ApiError && error.extra.fieldErrors) setFieldErrors(error.extra.fieldErrors)
      else setFormError(errorMessage(error))
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout title={strings.resetPassword.title} subtitle={strings.resetPassword.subtitle}>
      <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4">
        <Input
          label={strings.resetPassword.newPassword}
          type="password"
          autoComplete="new-password"
          dir="ltr"
          autoFocus
          value={newPassword}
          onChange={(e) => setNewPassword(e.target.value)}
          error={fieldErrors.newPassword}
          hint={strings.register.passwordRules}
        />
        <Input
          label={strings.resetPassword.confirmPassword}
          type="password"
          autoComplete="new-password"
          dir="ltr"
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          error={fieldErrors.confirmPassword}
        />
        {tokenExpired && (
          <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">
            {strings.resetPassword.invalidToken}.{' '}
            <Link to={ROUTES.forgotPassword} className="font-medium underline">
              {strings.resetPassword.startOver}
            </Link>
          </p>
        )}
        {formError && (
          <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">
            {formError}
          </p>
        )}
        <Button type="submit" loading={submitting} disabled={tokenExpired} className="w-full">
          {strings.resetPassword.submit}
        </Button>
      </form>
    </AuthLayout>
  )
}
