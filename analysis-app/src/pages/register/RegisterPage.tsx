import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { destinationFrom, readAuthState } from '../../auth/redirect'
import { useAuth } from '../../auth/useAuth'
import { Button } from '../../components/Button'
import { Input } from '../../components/Input'
import { LoadingState } from '../../components/LoadingState'
import { COMPANY_NAME_MAX_LENGTH } from '../../config/company'
import { ROUTES } from '../../config/routes'
import { strings } from '../../config/strings'
import { AuthLayout } from '../../layouts/AuthLayout'
import { ApiError } from '../../services'
import { errorMessage } from '../../utils/errors'
import { confirmPasswordError, passwordError } from '../../utils/passwordRules'

interface Fields {
  email: string
  companyName: string
  password: string
  confirmPassword: string
}

type FieldErrors = Partial<Record<keyof Fields, string>>

// Same rules as the backend's /auth/register; the server still has the final say.
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

function validate(fields: Fields): FieldErrors {
  const email = fields.email.trim()
  const companyName = fields.companyName.trim()
  const errors: FieldErrors = {}
  if (!email) errors.email = strings.register.emailRequired
  else if (!EMAIL_PATTERN.test(email)) errors.email = strings.register.emailInvalid
  if (!companyName) errors.companyName = strings.register.companyNameRequired
  else if (companyName.length > COMPANY_NAME_MAX_LENGTH) errors.companyName = strings.register.companyNameTooLong
  const password = passwordError(fields.password)
  if (password) errors.password = password
  const confirmPassword = confirmPasswordError(fields.password, fields.confirmPassword)
  if (confirmPassword) errors.confirmPassword = confirmPassword
  return errors
}

export function RegisterPage() {
  const { account, status, startRegister } = useAuth()
  const navigate = useNavigate()
  const authState = readAuthState(useLocation().state)
  const [fields, setFields] = useState<Fields>({
    email: authState.email ?? '',
    companyName: '',
    password: '',
    confirmPassword: '',
  })
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [emailTaken, setEmailTaken] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  if (status === 'loading') return <LoadingState />
  if (account) return <Navigate to={destinationFrom(authState)} replace />

  const update = (name: keyof Fields) => (event: { target: { value: string } }) =>
    setFields((current) => ({ ...current, [name]: event.target.value }))

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const errors = validate(fields)
    setFieldErrors(errors)
    setFormError(null)
    setEmailTaken(false)
    if (Object.keys(errors).length > 0) return

    setSubmitting(true)
    try {
      await startRegister(fields.email.trim(), fields.password, fields.companyName.trim())
      navigate(ROUTES.verify, { state: { from: authState.from, email: fields.email.trim() } })
    } catch (error) {
      if (error instanceof ApiError && error.code === 'email_taken') setEmailTaken(true)
      else if (error instanceof ApiError && error.extra.fieldErrors) setFieldErrors(error.extra.fieldErrors)
      else setFormError(errorMessage(error))
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title={strings.register.title}
      subtitle={strings.register.subtitle}
      footer={
        <>
          {strings.register.haveAccount}{' '}
          <Link to={ROUTES.login} state={{ from: authState.from }} className="font-medium text-primary hover:underline">
            {strings.register.goToLogin}
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4">
        <Input
          label={strings.register.email}
          type="email"
          autoComplete="email"
          dir="ltr"
          value={fields.email}
          onChange={update('email')}
          error={fieldErrors.email}
        />
        <Input
          label={strings.register.companyName}
          placeholder={strings.register.companyNamePlaceholder}
          autoComplete="organization"
          value={fields.companyName}
          onChange={update('companyName')}
          error={fieldErrors.companyName}
        />
        <Input
          label={strings.register.password}
          type="password"
          autoComplete="new-password"
          dir="ltr"
          value={fields.password}
          onChange={update('password')}
          error={fieldErrors.password}
          hint={strings.register.passwordRules}
        />
        <Input
          label={strings.register.confirmPassword}
          type="password"
          autoComplete="new-password"
          dir="ltr"
          value={fields.confirmPassword}
          onChange={update('confirmPassword')}
          error={fieldErrors.confirmPassword}
        />
        {emailTaken && (
          <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">
            {strings.register.emailTaken}.{' '}
            <Link to={ROUTES.login} className="font-medium underline">
              {strings.register.goToLogin}
            </Link>
          </p>
        )}
        {formError && (
          <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">
            {formError}
          </p>
        )}
        <Button type="submit" loading={submitting} className="mt-2 w-full">
          {strings.register.submit}
        </Button>
      </form>
    </AuthLayout>
  )
}
