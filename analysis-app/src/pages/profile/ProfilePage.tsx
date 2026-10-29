import { CheckCircle2, LogOut } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useAuth } from '../../auth/useAuth'
import { Button } from '../../components/Button'
import { Card } from '../../components/Card'
import { CopyableId } from '../../components/CopyableId'
import { ErrorState } from '../../components/ErrorState'
import { Input } from '../../components/Input'
import { LoadingState } from '../../components/LoadingState'
import { PageHeader } from '../../components/PageHeader'
import { COMPANY_NAME_MAX_LENGTH } from '../../config/company'
import { strings } from '../../config/strings'
import { useAsync } from '../../hooks/useAsync'
import { getCompanyProfile, updateCompanyName } from '../../services'
import type { CompanyProfile } from '../../types/company'
import { errorMessage } from '../../utils/errors'

function validateCompanyName(name: string): string | undefined {
  const trimmed = name.trim()
  if (!trimmed) return strings.profile.companyNameRequired
  if (trimmed.length > COMPANY_NAME_MAX_LENGTH) return strings.profile.companyNameTooLong
  return undefined
}

function CompanyForm({ initial }: { initial: CompanyProfile }) {
  const [name, setName] = useState(initial.companyName)
  const [fieldError, setFieldError] = useState<string>()
  const [saveError, setSaveError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)
  const [saving, setSaving] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const error = validateCompanyName(name)
    setFieldError(error)
    setSaveError(null)
    setSaved(false)
    if (error) return

    setSaving(true)
    try {
      const profile = await updateCompanyName(name)
      setName(profile.companyName)
      setSaved(true)
    } catch (err) {
      setSaveError(errorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4">
      <div className="flex flex-col gap-1.5">
        <span className="text-sm font-medium text-text">{strings.profile.companyId}</span>
        <CopyableId value={initial.companyId} className="text-sm" />
      </div>
      <Input
        label={strings.profile.companyName}
        placeholder={strings.profile.companyNamePlaceholder}
        value={name}
        onChange={(e) => {
          setName(e.target.value)
          setSaved(false)
        }}
        error={fieldError}
        required
      />
      {saved && (
        <p role="status" className="flex items-center gap-2 text-sm text-success">
          <CheckCircle2 aria-hidden className="size-4" />
          {strings.profile.saved}
        </p>
      )}
      {saveError && (
        <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">
          {saveError}
        </p>
      )}
      <div>
        <Button type="submit" loading={saving}>
          {strings.profile.save}
        </Button>
      </div>
    </form>
  )
}

export function ProfilePage() {
  const { user, signOut } = useAuth()
  const company = useAsync(getCompanyProfile)
  const [signingOut, setSigningOut] = useState(false)
  const [signOutError, setSignOutError] = useState<string | null>(null)

  async function handleSignOut() {
    setSigningOut(true)
    setSignOutError(null)
    try {
      await signOut()
    } catch (err) {
      setSignOutError(errorMessage(err))
      setSigningOut(false)
    }
  }

  return (
    <>
      <PageHeader title={strings.profile.title} />
      <div className="flex max-w-lg flex-col gap-5">
        <Card title={strings.profile.companyTitle}>
          {company.status === 'loading' && <LoadingState />}
          {company.status === 'error' && <ErrorState text={strings.profile.loadError} onRetry={company.reload} />}
          {company.status === 'success' && <CompanyForm initial={company.data} />}
        </Card>

        <Card title={strings.profile.accountTitle}>
          <div className="flex flex-col gap-4">
            <Input label={strings.profile.name} value={user?.name ?? ''} readOnly />
            <Input label={strings.profile.email} value={user?.email ?? ''} readOnly dir="ltr" />
            {signOutError && (
              <p role="alert" className="text-sm text-danger">
                {signOutError}
              </p>
            )}
            <div>
              <Button
                variant="secondary"
                loading={signingOut}
                icon={<LogOut aria-hidden className="size-4" />}
                onClick={handleSignOut}
              >
                {strings.profile.logout}
              </Button>
            </div>
          </div>
        </Card>
      </div>
    </>
  )
}
