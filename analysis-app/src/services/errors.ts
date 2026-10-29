export type ApiErrorCode =
  | 'invalid_credentials'
  | 'not_found'
  | 'unauthorized'
  | 'network'
  | 'validation_error'
  | 'company_incomplete'

/** Error thrown by every service function. Screens map `code` to a message. */
export class ApiError extends Error {
  readonly code: ApiErrorCode

  constructor(code: ApiErrorCode) {
    super(code)
    this.name = 'ApiError'
    this.code = code
  }
}
