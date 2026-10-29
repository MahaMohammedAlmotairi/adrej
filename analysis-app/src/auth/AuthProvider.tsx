import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { getCurrentUser, login, logout } from '../services'
import type { User } from '../types/auth'
import { AuthContext, type AuthContextValue } from './AuthContext'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [status, setStatus] = useState<AuthContextValue['status']>('loading')

  useEffect(() => {
    let cancelled = false
    getCurrentUser()
      .catch(() => null)
      .then((restored) => {
        if (cancelled) return
        setUser(restored)
        setStatus('ready')
      })
    return () => {
      cancelled = true
    }
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      status,
      signIn: async (email, password) => setUser(await login(email, password)),
      signOut: async () => {
        await logout()
        setUser(null)
      },
    }),
    [user, status],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
