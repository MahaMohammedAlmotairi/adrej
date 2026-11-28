import { FileText, LogOut } from 'lucide-react'
import { useState } from 'react'
import { useAuth } from '../../auth/useAuth'
import { Button } from '../../components/Button'
import { Card } from '../../components/Card'
import { CopyableId } from '../../components/CopyableId'
import { ErrorState } from '../../components/ErrorState'
import { Input } from '../../components/Input'
import { LoadingState } from '../../components/LoadingState'
import { PageHeader } from '../../components/PageHeader'
import { PolicyViewModal } from '../../components/PolicyViewModal'
import { strings } from '../../config/strings'
import { useAsync } from '../../hooks/useAsync'
import { getCompanyProfile } from '../../services'
import { errorMessage } from '../../utils/errors'
import { formatDate } from '../../utils/format'

export function ProfilePage() {
  const { account, signOut } = useAuth()
  const company = useAsync(getCompanyProfile)
  const [signingOut, setSigningOut] = useState(false)
  const [signOutError, setSignOutError] = useState<string | null>(null)
  const [policyOpen, setPolicyOpen] = useState(false)
  const user = account?.user

  async function handleSignOut() {
    setSigningOut(true)
    setSignOutError(null)
    try {
      await signOut()
    } catch (err) {
      // The local session is cleared anyway; this only reports the failed backend call.
      setSignOutError(errorMessage(err))
      setSigningOut(false)
    }
  }

  return (
    <div className="mx-auto w-full max-w-5xl">
      <PageHeader title={strings.profile.title} subtitle={strings.profile.subtitle} />
      <div className="flex flex-col gap-5">
        <div className="grid gap-5 md:grid-cols-2">
          <Card title={strings.profile.companyTitle}>
            {company.status === 'loading' && <LoadingState />}
            {company.status === 'error' && <ErrorState text={strings.profile.loadError} onRetry={company.reload} />}
            {company.status === 'success' && (
              <div className="flex flex-col gap-4">
                <Input
                  label={strings.profile.companyName}
                  value={company.data.companyName}
                  readOnly
                />
                <div className="flex flex-col gap-1.5">
                  <span className="text-sm font-medium text-text">{strings.profile.companyId}</span>
                  <CopyableId value={company.data.companyId} className="text-sm" />
                </div>
              </div>
            )}
          </Card>

          <Card title={strings.profile.accountTitle}>
            <div className="flex flex-col gap-4">
              <Input label={strings.profile.email} value={account?.user.email ?? ''} readOnly dir="ltr" />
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

        {/* The policy the user accepted. The app is only usable after accepting the current version, so it is that one. */}
        <Card title={strings.policy.title}>
          <div className="flex flex-col gap-4">
            <dl className="grid gap-4 text-sm sm:grid-cols-3">
              <div className="flex flex-col gap-1">
                <dt className="font-medium text-muted">{strings.profile.policyAcceptedAt}</dt>
                <dd className="text-text">{user?.policyAcceptedAt ? formatDate(user.policyAcceptedAt) : '—'}</dd>
              </div>
              <div className="flex flex-col gap-1">
                <dt className="font-medium text-muted">{strings.profile.policyVersion}</dt>
                <dd className="text-text">
                  <bdi dir="ltr">{user?.currentPolicyVersion ?? '—'}</bdi>
                </dd>
              </div>
              <div className="flex flex-col gap-1">
                <dt className="font-medium text-muted">{strings.profile.policyLanguage}</dt>
                <dd className="text-text">
                  {user?.policyAcceptedLanguage
                    ? strings.profile.policyLanguages[user.policyAcceptedLanguage]
                    : strings.profile.policyLanguageUnknown}
                </dd>
              </div>
            </dl>
            <div>
              <Button
                variant="secondary"
                icon={<FileText aria-hidden className="size-4" />}
                onClick={() => setPolicyOpen(true)}
              >
                {strings.profile.viewPolicy}
              </Button>
            </div>
          </div>
        </Card>
      </div>
      {policyOpen && <PolicyViewModal onClose={() => setPolicyOpen(false)} />}
    </div>
  )
}
