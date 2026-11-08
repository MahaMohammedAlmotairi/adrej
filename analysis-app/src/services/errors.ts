export type ApiErrorCode =
  // Backend auth errors
  | 'invalid_credentials'
  | 'email_taken'
  | 'invalid_code'
  | 'expired'
  | 'too_many_attempts'
  | 'invalid_challenge'
  | 'resend_too_soon'
  | 'resend_limit_reached'
  | 'email_send_failed'
  | 'invalid_reset_token'
  | 'unauthorized'
  // Client-side and mock errors
  | 'validation_error'
  | 'network'
  | 'not_found'
  | 'company_incomplete'
  | 'unknown'

/** Extra fields the backend sends with some errors, already in camelCase. */
export interface ApiErrorExtra {
  remainingAttempts?: number
  resendAvailableAt?: string
  /** Field-level messages from a 422 response, keyed by camelCase field name. */
  fieldErrors?: Record<string, string>
}

/** Error thrown by every service function. Screens map `code` to a message. */
export class ApiError extends Error {
  readonly code: ApiErrorCode
  readonly extra: ApiErrorExtra

  constructor(code: ApiErrorCode, extra: ApiErrorExtra = {}) {
    super(code)
    this.name = 'ApiError'
    this.code = code
    this.extra = extra
  }
}
