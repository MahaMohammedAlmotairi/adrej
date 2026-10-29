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
  verifyCode: (code: string) => Promise<void>
  resendCode: () => Promise<void>
  /** Moves the resend countdown, e.g. after a resend_too_soon error. */
  setResendAvailableAt: (iso: string) => void
  clearChallenge: () => void
  signOut: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)
