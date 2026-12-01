import { strings } from '../config/strings'
import { ApiError } from '../services'

/**
 * User-facing message for any error thrown by a service call. A code the table does not know falls back to the
 * generic message. A document error about one file names that file (the user's own file name).
 */
export function errorMessage(error: unknown): string {
  if (!(error instanceof ApiError)) return strings.common.genericError
  const table = strings.errors as Record<string, string | undefined>
  const message = (table[error.code] ?? strings.common.genericError)
    .replace('{status}', String(error.extra.status ?? '?'))
    .replace('{maxMb}', String(error.extra.maxMb ?? '?'))
    .replace('{maxFiles}', String(error.extra.maxFiles ?? '?'))
  if (!error.extra.fileName) return message
  return strings.common.fileError.replace('{file}', error.extra.fileName).replace('{message}', message)
}

export function isNotFound(error: unknown): boolean {
  return error instanceof ApiError && error.code === 'not_found'
}
