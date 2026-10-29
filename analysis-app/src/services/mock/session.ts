import type { Session } from '../../types/auth'
import { ApiError } from '../errors'
import { readJson } from './storage'

export const SESSION_KEY = 'adrej.session'

/** Email of the signed-in user; the mock uses it the way a backend uses the auth token. */
export function requireUserEmail(): string {
  const email = readJson<Session | null>(SESSION_KEY, null)?.user.email
  if (!email) throw new ApiError('unauthorized')
  return email
}
