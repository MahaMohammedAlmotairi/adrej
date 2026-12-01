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
  // Terms of use and privacy policy
  | 'policy_not_accepted'
  | 'policy_version_mismatch'
  // Backend assessment errors
  | 'company_incomplete'
  | 'assessment_in_progress'
  // Readiness report PDF
  | 'report_not_ready'
  | 'report_engine_unavailable'
  // Document upload and lookup (backend app/errors/documents.py)
  | 'document_type_not_allowed'
  | 'too_many_files'
  | 'file_too_large'
  | 'empty_file'
  | 'unsupported_file_type'
  | 'password_protected_file'
  | 'corrupted_file'
  | 'document_not_found'
  | 'document_storage_failed'
  // Any server error no other code describes (backend app/main.py, internal_error)
  | 'internal_error'
  // Stored data that cannot be decrypted (wrong FILE_ENCRYPTION_KEY or modified data)
  | 'decryption_failed'
  // Client-side errors
  | 'validation_error'
  | 'network'
  | 'not_found'
  /** The server answered with something that is not its JSON error (e.g. a bare 500 page). */
  | 'unexpected_response'
  | 'unknown'

/** Extra fields the backend sends with some errors, already in camelCase. */
export interface ApiErrorExtra {
  remainingAttempts?: number
  resendAvailableAt?: string
  /** Field-level messages from a 422 response, keyed by camelCase field name. */
  fieldErrors?: Record<string, string>
  /** With assessment_in_progress: the assessment that is still running. */
  assessmentId?: string
  /** With policy_not_accepted / policy_version_mismatch: the version the user must accept. */
  currentPolicyVersion?: string
  /** With unexpected_response: the HTTP status code, shown in the message. */
  status?: number
  /** With a document error about one file: the user's own file name (never a server path). */
  fileName?: string
  /** With file_too_large: the per-file limit in MB. */
  maxMb?: number
  /** With too_many_files: how many files one upload may hold. */
  maxFiles?: number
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
