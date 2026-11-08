import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { destinationFrom, readAuthState } from '../../auth/redirect'
import { useAuth } from '../../auth/useAuth'
import { Button } from '../../components/Button'
import { Input } from '../../components/Input'
import { LoadingState } from '../../components/LoadingState'
import { ROUTES } from '../../config/routes'
import { strings } from '../../config/strings'
import { AuthLayout } from '../../layouts/AuthLayout'
import { errorMessage } from '../../utils/errors'

interface FieldErrors {
  email?: string
  password?: string
}

export function LoginPage() {
  const { account, status, startLogin } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const authState = readAuthState(location.state)
  const [email, setEmail] = useState(authState.email ?? '')
  const [password, setPassword] = useState('')
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  if (status === 'loading') return <LoadingState />
  if (account) return <Navigate to={destinationFrom(authState)} replace />

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const errors: FieldErrors = {
      email: email.trim() ? undefined : strings.login.emailRequired,
      password: password ? undefined : strings.login.passwordRequired,
    }
    setFieldErrors(errors)
    setFormError(null)
    if (errors.email || errors.password) return

    setSubmitting(true)
    try {
      await startLogin(email, password)
      navigate(ROUTES.verify, { state: { from: authState.from, email: email.trim() } })
    } catch (error) {
      setFormError(errorMessage(error))
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title={strings.login.title}
      subtitle={strings.login.subtitle}
      footer={
        <>
          {strings.login.noAccount}{' '}
          <Link to={ROUTES.register} state={{ from: authState.from }} className="font-medium text-primary hover:underline">
            {strings.login.createAccount}
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4">
        {authState.notice && (
          <p role="status" className="rounded-lg bg-warning/10 px-3 py-2 text-sm text-warning">
            {authState.notice}
          </p>
        )}
        <Input
          label={strings.login.email}
          type="email"
          autoComplete="email"
          dir="ltr"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          error={fieldErrors.email}
        />
        <Input
          label={strings.login.password}
          type="password"
          autoComplete="current-password"
          dir="ltr"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          error={fieldErrors.password}
        />
        <Link to={ROUTES.forgotPassword} className="-mt-2 w-fit text-sm font-medium text-primary hover:underline">
          {strings.login.forgotPassword}
        </Link>
        {formError && (
          <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">
            {formError}
          </p>
        )}
        <Button type="submit" loading={submitting} className="mt-2 w-full">
          {strings.login.submit}
        </Button>
      </form>
    </AuthLayout>
  )
}
