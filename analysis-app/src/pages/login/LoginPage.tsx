import { useState, type FormEvent } from 'react'
import { Navigate, useLocation, useNavigate, type Location } from 'react-router-dom'
import { useAuth } from '../../auth/useAuth'
import { Button } from '../../components/Button'
import { Card } from '../../components/Card'
import { DevBanner } from '../../components/DevBanner'
import { Input } from '../../components/Input'
import { LoadingState } from '../../components/LoadingState'
import { ROUTES } from '../../config/routes'
import { strings } from '../../config/strings'
import { errorMessage } from '../../utils/errors'

interface FieldErrors {
  email?: string
  password?: string
}

export function LoginPage() {
  const { user, status, signIn } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const from = (location.state as { from?: Location } | null)?.from
  const destination = from ? `${from.pathname}${from.search}` : ROUTES.home

  if (status === 'loading') return <LoadingState />
  if (user) return <Navigate to={destination} replace />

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
      await signIn(email, password)
      navigate(destination, { replace: true })
    } catch (error) {
      setFormError(errorMessage(error))
      setSubmitting(false)
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-page">
      <DevBanner />
      <div className="flex flex-1 items-center justify-center px-4 py-10">
        <div className="w-full max-w-sm">
          <div className="mb-6 text-center">
            <p className="text-3xl font-bold text-primary">{strings.appName}</p>
            <p className="mt-1 text-sm text-muted">{strings.appTagline}</p>
          </div>
          <Card>
            <h1 className="text-xl font-bold text-text">{strings.login.title}</h1>
            <p className="mt-1 mb-6 text-sm text-muted">{strings.login.subtitle}</p>
            <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4">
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
              {formError && (
                <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">
                  {formError}
                </p>
              )}
              <Button type="submit" loading={submitting} className="mt-2 w-full">
                {strings.login.submit}
              </Button>
            </form>
          </Card>
        </div>
      </div>
    </div>
  )
}
