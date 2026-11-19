import { createContext } from 'react'
import type { Account, Challenge } from '../types/auth'

export interface AuthContextValue {
  /** The signed-in user and company, or null when signed out. */
  account: Account | null
  /** 'loading' while a stored session is restored; 'error' if the backend couldn't be reached. */
  status: 'loading' | 'ready' | 'error'
  /** True after the user logged out on purpose (vs. an expired session). */
  signedOutByUser: boolean
  retry: () => void
  /** The pending email code after register/login. Memory only: lost on reload by design. */
  challenge: Challenge | null
  startRegister: (email: string, password: string, companyName: string) => Promise<void>
  startLogin: (email: string, password: string) => Promise<void>
  startPasswordReset: (email: string) => Promise<void>
  /**
   * Checks the code for the pending challenge. Register/login challenges sign in ('signed_in');
   * reset challenges store a reset token instead ('reset_ready').
   */
  verifyCode: (code: string) => Promise<'signed_in' | 'reset_ready'>
  resendCode: () => Promise<void>
  /** Moves the resend countdown, e.g. after a resend_too_soon error. */
  setResendAvailableAt: (iso: string) => void
  clearChallenge: () => void
  /** Set after a correct reset code; needed by /reset-password. Memory only. */
  resetToken: string | null
  /** Sets the new password with the stored reset token, then signs in. */
  completePasswordReset: (newPassword: string) => Promise<void>
  signOut: () => Promise<void>
  /**
   * Accepts the terms of use and privacy policy in the version the backend sent (account.user.currentPolicyVersion).
   * If the policy changed meanwhile, the account is refreshed (so the new version is shown) and the error is rethrown.
   */
  acceptPolicy: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)
