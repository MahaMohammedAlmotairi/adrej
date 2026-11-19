import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { ErrorState } from '../components/ErrorState'
import { PolicyConsentModal } from '../components/PolicyConsentModal'
import { LoadingState } from '../components/LoadingState'
import { ROUTES } from '../config/routes'
import { strings } from '../config/strings'
import { useAuth } from './useAuth'

/**
 * Renders children only when signed in; otherwise sends the user to /login.
 * After an expired session the page is remembered so login returns to it; after a deliberate logout it isn't.
 * Until the current terms of use and privacy policy are accepted, only the consent modal is shown, so no page
 * of the app renders or loads data first.
 */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { account, status, retry, signedOutByUser } = useAuth()
  const location = useLocation()

  if (status === 'loading') return <LoadingState />
  if (status === 'error') return <ErrorState text={strings.errors.network} onRetry={retry} />
  if (!account) return <Navigate to={ROUTES.login} replace state={signedOutByUser ? undefined : { from: location }} />
  if (!account.user.policyAccepted) return <PolicyConsentModal />
  return children
}
