import { LogOut } from 'lucide-react'
import { useState } from 'react'
import { useAuth } from '../../auth/useAuth'
import { Button } from '../../components/Button'
import { Card } from '../../components/Card'
import { CopyableId } from '../../components/CopyableId'
import { ErrorState } from '../../components/ErrorState'
import { Input } from '../../components/Input'
import { LoadingState } from '../../components/LoadingState'
import { PageHeader } from '../../components/PageHeader'
import { strings } from '../../config/strings'
import { useAsync } from '../../hooks/useAsync'
import { getCompanyProfile } from '../../services'
import { errorMessage } from '../../utils/errors'
import { ProfileQuestionsForm } from './ProfileQuestionsForm'

export function ProfilePage() {
  const { account, signOut } = useAuth()
  const company = useAsync(getCompanyProfile)
  const [signingOut, setSigningOut] = useState(false)
  const [signOutError, setSignOutError] = useState<string | null>(null)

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
    <>
      <PageHeader title={strings.profile.title} />
      <div className="flex max-w-lg flex-col gap-5">
        <Card title={strings.profile.companyTitle}>
          {company.status === 'loading' && <LoadingState />}
          {company.status === 'error' && <ErrorState text={strings.profile.loadError} onRetry={company.reload} />}
          {company.status === 'success' && (
            <div className="flex flex-col gap-4">
              <div className="flex flex-col gap-1.5">
                <span className="text-sm font-medium text-text">{strings.profile.companyId}</span>
                <CopyableId value={company.data.companyId} className="text-sm" />
              </div>
              <Input label={strings.profile.companyName} value={company.data.companyName} readOnly />
            </div>
          )}
        </Card>

        {company.status === 'success' && <ProfileQuestionsForm key={company.data.companyId} initial={company.data} />}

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
    </>
  )
}
