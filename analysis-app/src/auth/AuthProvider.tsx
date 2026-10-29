import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import {
  ApiError,
  forgotPassword,
  hasStoredSession,
  login,
  logout,
  me,
  onUnauthorized,
  register,
  resendOtp,
  resetPassword,
  verifyOtp,
  verifyResetCode,
} from '../services'
import type { Account, Challenge } from '../types/auth'
import { AuthContext, type AuthContextValue } from './AuthContext'

interface SessionState {
  status: AuthContextValue['status']
  account: Account | null
  signedOutByUser?: boolean
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<SessionState>(() => ({
    status: hasStoredSession() ? 'loading' : 'ready',
    account: null,
  }))
  const [challenge, setChallenge] = useState<Challenge | null>(null)
  const [resetToken, setResetToken] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)

  // Restore a stored session on start (and on retry).
  useEffect(() => {
    if (!hasStoredSession()) return
    let cancelled = false
    me().then(
      (account) => !cancelled && setSession({ status: 'ready', account }),
      (error: unknown) => {
        if (cancelled) return
        // A 401 already cleared the token: treat as signed out. Anything else is retryable.
        const signedOut = error instanceof ApiError && error.code === 'unauthorized'
        setSession({ status: signedOut ? 'ready' : 'error', account: null })
      },
    )
    return () => {
      cancelled = true
    }
  }, [attempt])

  // Any 401 on an authenticated call signs the user out; RequireAuth then redirects to /login.
  useEffect(() => onUnauthorized(() => setSession({ status: 'ready', account: null })), [])

  const retry = useCallback(() => {
    setSession({ status: 'loading', account: null })
    setAttempt((n) => n + 1)
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      account: session.account,
      status: session.status,
      signedOutByUser: Boolean(session.signedOutByUser),
      retry,
      challenge,
      startRegister: async (email, password, companyName) => setChallenge(await register(email, password, companyName)),
      startLogin: async (email, password) => setChallenge(await login(email, password)),
      startPasswordReset: async (email) => {
        setResetToken(null)
        setChallenge(await forgotPassword(email))
      },
      verifyCode: async (code) => {
        if (!challenge) throw new ApiError('invalid_challenge')
        if (challenge.purpose === 'reset') {
          const { resetToken: token } = await verifyResetCode(challenge.challengeId, code)
          setResetToken(token)
          setChallenge(null)
          return 'reset_ready'
        }
        const { user, company } = await verifyOtp(challenge.challengeId, code)
        setSession({ status: 'ready', account: { user, company } })
        setChallenge(null)
        return 'signed_in'
      },
      resendCode: async () => {
        if (!challenge) throw new ApiError('invalid_challenge')
        const result = await resendOtp(challenge.challengeId)
        setChallenge((current) => current && { ...current, ...result })
      },
      setResendAvailableAt: (iso) => setChallenge((current) => current && { ...current, resendAvailableAt: iso }),
      clearChallenge: () => setChallenge(null),
      resetToken,
      completePasswordReset: async (newPassword) => {
        if (!resetToken) throw new ApiError('invalid_reset_token')
        const { user, company } = await resetPassword(resetToken, newPassword)
        setSession({ status: 'ready', account: { user, company } })
        setResetToken(null)
      },
      signOut: async () => {
        try {
          await logout()
        } finally {
          setSession({ status: 'ready', account: null, signedOutByUser: true })
        }
      },
    }),
    [session, challenge, resetToken, retry],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
