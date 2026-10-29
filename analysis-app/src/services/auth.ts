import type { Session, User } from '../types/auth'
import { ApiError } from './errors'
import { networkDelay } from './mock/latency'
import { SESSION_KEY } from './mock/session'
import { readJson, removeKey, writeJson } from './mock/storage'

/** Mock: any non-empty email and password succeed. */
export async function login(email: string, password: string): Promise<User> {
  await networkDelay()
  const trimmed = email.trim()
  if (!trimmed || !password) throw new ApiError('invalid_credentials')
  const session: Session = {
    token: `mock-${Date.now().toString(36)}`,
    user: { email: trimmed, name: trimmed.split('@')[0] },
  }
  writeJson(SESSION_KEY, session)
  return session.user
}

export async function logout(): Promise<void> {
  await networkDelay()
  removeKey(SESSION_KEY)
}

/** Restores the signed-in user on page load, or null when signed out. */
export async function getCurrentUser(): Promise<User | null> {
  return readJson<Session | null>(SESSION_KEY, null)?.user ?? null
}
