/** Real /auth endpoints. snake_case stays inside this file; callers get camelCase types. */

import type { Language } from '../i18n/language'
import type { Account, Challenge, ResendResult, ResetToken, Session, User } from '../types/auth'
import { setCurrentAccount } from './accountCache'
import { toCompany, type CompanyDto } from './companyDto'
import { apiRequest } from './http'
import { clearToken, getToken, setToken } from './tokenStore'

interface UserDto {
  id: number | string
  email: string
  is_active: boolean
  created_at: string
  policy_accepted: boolean
  policy_accepted_at: string | null
  policy_accepted_language: Language | null
  current_policy_version: string
}

interface MeDto {
  user: UserDto
  company: CompanyDto
}

interface SessionDto extends MeDto {
  token: string
  token_type: 'bearer'
  expires_at: string
}

interface ChallengeDto {
  challenge_id: string
  masked_email: string
  purpose: 'register' | 'login' | 'reset'
  expires_at: string
  resend_available_at: string
}

interface ResetTokenDto {
  reset_token: string
  expires_at: string
}

interface ResendDto {
  resend_available_at: string
  expires_at: string
}

const toUser = (dto: UserDto): User => ({
  id: String(dto.id),
  email: dto.email,
  isActive: dto.is_active,
  createdAt: dto.created_at,
  policyAccepted: dto.policy_accepted,
  policyAcceptedAt: dto.policy_accepted_at,
  policyAcceptedLanguage: dto.policy_accepted_language,
  currentPolicyVersion: dto.current_policy_version,
})

const toAccount = (dto: MeDto): Account => ({ user: toUser(dto.user), company: toCompany(dto.company) })

const toChallenge = (dto: ChallengeDto): Challenge => ({
  challengeId: dto.challenge_id,
  maskedEmail: dto.masked_email,
  purpose: dto.purpose,
  expiresAt: dto.expires_at,
  resendAvailableAt: dto.resend_available_at,
})

/** Creates an inactive account and emails a verification code. */
export async function register(email: string, password: string, companyName: string): Promise<Challenge> {
  const dto = await apiRequest<ChallengeDto>('/auth/register', {
    method: 'POST',
    body: { email, password, company_name: companyName },
  })
  return toChallenge(dto)
}

/** Checks the password and emails a code. No session until verifyOtp. */
export async function login(email: string, password: string): Promise<Challenge> {
  const dto = await apiRequest<ChallengeDto>('/auth/login', { method: 'POST', body: { email, password } })
  return toChallenge(dto)
}

/** Exchanges the emailed code for a session and stores its token. */
export async function verifyOtp(challengeId: string, code: string): Promise<Session> {
  const dto = await apiRequest<SessionDto>('/auth/verify-otp', {
    method: 'POST',
    body: { challenge_id: challengeId, code },
  })
  setToken(dto.token)
  const session: Session = { ...toAccount(dto), token: dto.token, expiresAt: dto.expires_at }
  setCurrentAccount(session)
  return session
}

/**
 * Emails a reset code. The response looks the same whether or not the email is registered;
 * for an unknown email no code is sent and the challenge can't be verified.
 */
export async function forgotPassword(email: string): Promise<Challenge> {
  return toChallenge(await apiRequest<ChallengeDto>('/auth/forgot-password', { method: 'POST', body: { email } }))
}

/** Checks a reset code. Returns a short-lived reset token, not a session. */
export async function verifyResetCode(challengeId: string, code: string): Promise<ResetToken> {
  const dto = await apiRequest<ResetTokenDto>('/auth/reset-password/verify', {
    method: 'POST',
    body: { challenge_id: challengeId, code },
  })
  return { resetToken: dto.reset_token, expiresAt: dto.expires_at }
}

/** Sets the new password. The backend logs out every other session and returns a new one. */
export async function resetPassword(resetToken: string, newPassword: string): Promise<Session> {
  const dto = await apiRequest<SessionDto>('/auth/reset-password', {
    method: 'POST',
    body: { reset_token: resetToken, new_password: newPassword },
  })
  setToken(dto.token)
  const session: Session = { ...toAccount(dto), token: dto.token, expiresAt: dto.expires_at }
  setCurrentAccount(session)
  return session
}

export async function resendOtp(challengeId: string): Promise<ResendResult> {
  const dto = await apiRequest<ResendDto>('/auth/resend-otp', { method: 'POST', body: { challenge_id: challengeId } })
  return { resendAvailableAt: dto.resend_available_at, expiresAt: dto.expires_at }
}

/** Ends the session on the backend, then clears the local token even if that call fails. */
export async function logout(): Promise<void> {
  try {
    await apiRequest<void>('/auth/logout', { method: 'POST', auth: true })
  } finally {
    clearToken()
    setCurrentAccount(null)
  }
}

export async function me(): Promise<Account> {
  const account = toAccount(await apiRequest<MeDto>('/auth/me', { auth: true }))
  setCurrentAccount(account)
  return account
}

/**
 * Records that the user accepted the terms of use and privacy policy. `version` must be the
 * currentPolicyVersion the backend sent (the one shown), never a constant kept in the frontend. `language` is the
 * interface language the text was shown in; the backend records it with the acceptance.
 */
export async function acceptPolicy(version: string, language: Language): Promise<Account> {
  const account = toAccount(
    await apiRequest<MeDto>('/auth/accept-policy', {
      method: 'POST',
      body: { policy_version: version, language },
      auth: true,
    }),
  )
  setCurrentAccount(account)
  return account
}

/** True when a token is stored, so the app should restore the session with me(). */
export function hasStoredSession(): boolean {
  return getToken() !== null
}
