import { strings } from '../config/strings'
import { ApiError } from '../services'

/** User-facing message for any error thrown by a service call. */
export function errorMessage(error: unknown): string {
  if (!(error instanceof ApiError)) return strings.common.genericError
  const message: string = strings.errors[error.code] ?? strings.common.genericError
  return message.replace('{status}', String(error.extra.status ?? '?'))
}

export function isNotFound(error: unknown): boolean {
  return error instanceof ApiError && error.code === 'not_found'
}
