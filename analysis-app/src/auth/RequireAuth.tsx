import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { LoadingState } from '../components/LoadingState'
import { ROUTES } from '../config/routes'
import { useAuth } from './useAuth'

/** Renders children only when signed in; otherwise sends the user to /login. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { user, status } = useAuth()
  const location = useLocation()

  if (status === 'loading') return <LoadingState />
  if (!user) return <Navigate to={ROUTES.login} replace state={{ from: location }} />
  return children
}
