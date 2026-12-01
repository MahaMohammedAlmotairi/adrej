import { strings } from '../config/strings'
import { ApiError, type ApiErrorCode, type ApiErrorExtra } from './errors'
import { clearToken, getToken } from './tokenStore'

const API_BASE_URL: string = import.meta.env.VITE_API_BASE_URL || '/api'

type UnauthorizedListener = () => void
const unauthorizedListeners = new Set<UnauthorizedListener>()

/** Called whenever an authenticated request gets 401; the token is already cleared. */
export function onUnauthorized(listener: UnauthorizedListener): () => void {
  unauthorizedListeners.add(listener)
  return () => {
    unauthorizedListeners.delete(listener)
  }
}

type PolicyRequiredListener = (currentPolicyVersion: string) => void
const policyRequiredListeners = new Set<PolicyRequiredListener>()

/**
 * Called when the backend refuses a request because the current policy is not accepted
 * (e.g. the version changed during the session), so the consent modal can show again.
 */
export function onPolicyRequired(listener: PolicyRequiredListener): () => void {
  policyRequiredListeners.add(listener)
  return () => {
    policyRequiredListeners.delete(listener)
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  /** Sent as JSON, or as multipart/form-data when it is a FormData (file uploads). */
  body?: unknown
  /** Attach the stored token. 401s on these requests sign the user out. */
  auth?: boolean
}

interface ValidationIssue {
  loc?: Array<string | number>
  type?: string
}

function snakeToCamel(name: string): string {
  return name.replace(/_([a-z])/g, (_, c: string) => c.toUpperCase())
}

/** FastAPI 422 → { fieldName: Arabic message }, using the first issue per field. */
function toFieldErrors(issues: ValidationIssue[]): Record<string, string> {
  const fieldErrors: Record<string, string> = {}
  for (const issue of issues) {
    const field = issue.loc?.filter((part) => part !== 'body').at(-1)
    if (field === undefined) continue
    const key = snakeToCamel(String(field))
    const messages = strings.validation as Record<string, string>
    fieldErrors[key] ??= messages[issue.type ?? ''] ?? strings.validation.default
  }
  return fieldErrors
}

/** Backend error extras are snake_case; screens only see camelCase. */
function toExtra(detail: Record<string, unknown>): ApiErrorExtra {
  const extra: ApiErrorExtra = {}
  if (typeof detail.remaining_attempts === 'number') extra.remainingAttempts = detail.remaining_attempts
  if (typeof detail.resend_available_at === 'string') extra.resendAvailableAt = detail.resend_available_at
  if (typeof detail.assessment_id === 'number') extra.assessmentId = String(detail.assessment_id)
  if (typeof detail.current_policy_version === 'string') extra.currentPolicyVersion = detail.current_policy_version
  if (typeof detail.file_name === 'string') extra.fileName = detail.file_name
  if (typeof detail.max_mb === 'number') extra.maxMb = detail.max_mb
  if (typeof detail.max_files === 'number') extra.maxFiles = detail.max_files
  return extra
}

/**
 * A response that is not the backend's JSON error. Only the status code is logged, never the body: it may hold
 * company data or a server trace.
 */
function unexpectedResponse(response: Response): ApiError {
  console.error(`Adrej API: unexpected response, HTTP ${response.status}`)
  return new ApiError('unexpected_response', { status: response.status })
}

async function toApiError(response: Response): Promise<ApiError> {
  const text = await response.text()
  // An empty 5xx means no backend answered (e.g. the dev proxy couldn't connect).
  if (!text && response.status >= 500) return new ApiError('network')

  let body: unknown
  try {
    body = JSON.parse(text)
  } catch {
    return unexpectedResponse(response)
  }
  if (!body || typeof body !== 'object') return unexpectedResponse(response)
  const detail = (body as { detail?: unknown }).detail

  if (response.status === 422 && Array.isArray(detail)) {
    return new ApiError('validation_error', { fieldErrors: toFieldErrors(detail as ValidationIssue[]) })
  }
  if (detail && typeof detail === 'object' && 'code' in detail) {
    const record = detail as Record<string, unknown>
    return new ApiError(record.code as ApiErrorCode, toExtra(record))
  }
  return new ApiError(response.status === 401 ? 'unauthorized' : 'unknown')
}

/** Request to the backend. Throws ApiError for every failure, including network errors. */
export async function apiRequest<T>(path: string, { method = 'GET', body, auth = false }: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  const isForm = body instanceof FormData
  // The browser sets the multipart Content-Type itself, with its boundary.
  if (body !== undefined && !isForm) headers['Content-Type'] = 'application/json'
  const token = auth ? getToken() : null
  if (token) headers.Authorization = `Bearer ${token}`

  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
    })
  } catch {
    throw new ApiError('network')
  }

  if (!response.ok) {
    const error = await toApiError(response)
    if (auth && response.status === 401) {
      clearToken()
      unauthorizedListeners.forEach((listener) => listener())
    }
    if (auth && error.code === 'policy_not_accepted' && error.extra.currentPolicyVersion) {
      const version = error.extra.currentPolicyVersion
      policyRequiredListeners.forEach((listener) => listener(version))
    }
    throw error
  }

  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

/** "attachment; filename=...; filename*=UTF-8''..." → the UTF-8 file name (RFC 6266), or the plain one. */
function filenameFrom(disposition: string | null): string | undefined {
  if (!disposition) return undefined
  const encoded = /filename\*=UTF-8''([^;]+)/i.exec(disposition)
  if (encoded) {
    try {
      return decodeURIComponent(encoded[1].trim())
    } catch {
      // fall through to the plain name
    }
  }
  return /filename="([^"]+)"/i.exec(disposition)?.[1]
}

/**
 * Authenticated GET of a file (the report PDF). Errors follow apiRequest: ApiError, and 401 signs the user out.
 * The file stays in memory; the caller saves it.
 */
export async function apiDownload(path: string): Promise<{ blob: Blob; filename?: string }> {
  const headers: Record<string, string> = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`

  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { headers })
  } catch {
    throw new ApiError('network')
  }
  if (!response.ok) {
    const error = await toApiError(response)
    if (response.status === 401) {
      clearToken()
      unauthorizedListeners.forEach((listener) => listener())
    }
    throw error
  }
  return { blob: await response.blob(), filename: filenameFrom(response.headers.get('Content-Disposition')) }
}
