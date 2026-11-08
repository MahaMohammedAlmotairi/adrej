import type { Location } from 'react-router-dom'
import { ROUTES } from '../config/routes'

/** Router state carried through /login → /verify so the user lands where they started. */
export interface AuthRedirectState {
  from?: Location
  /** A message to show on /login, e.g. why the verification was cancelled. */
  notice?: string
  /** The email typed before /verify, so going back can prefill it. Kept in router state only. */
  email?: string
}

export function readAuthState(state: unknown): AuthRedirectState {
  return (state as AuthRedirectState | null) ?? {}
}

export function destinationFrom(state: AuthRedirectState): string {
  const { from } = state
  return from ? `${from.pathname}${from.search}` : ROUTES.home
}
