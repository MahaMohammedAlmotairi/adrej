import type { ProfileAnswers, ProfileStatus } from './company'

/** IDs are opaque strings: display them as-is, never parse them. */

export interface User {
  id: string
  email: string
  isActive: boolean
  createdAt: string
}

export interface Company extends ProfileAnswers, ProfileStatus {
  id: string
  name: string
  createdAt: string
}

export interface Account {
  user: User
  company: Company
}

export interface Session extends Account {
  token: string
  expiresAt: string
}

/** "register" activates the account; "login" starts a session; "reset" leads to a password reset token. */
export type ChallengePurpose = 'register' | 'login' | 'reset'

/** A pending email code. Kept in memory only. */
export interface Challenge {
  challengeId: string
  maskedEmail: string
  purpose: ChallengePurpose
  expiresAt: string
  resendAvailableAt: string
}

/** Proof of a correct reset code; lets the user set a new password once. Memory only. */
export interface ResetToken {
  resetToken: string
  expiresAt: string
}

export interface ResendResult {
  resendAvailableAt: string
  expiresAt: string
}
