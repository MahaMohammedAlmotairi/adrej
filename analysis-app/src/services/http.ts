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
  return extra
}

async function toApiError(response: Response): Promise<ApiError> {
  const text = await response.text()
  // An empty 5xx means no backend answered (e.g. the dev proxy couldn't connect).
  if (!text && response.status >= 500) return new ApiError('network')

  let body: unknown
  try {
    body = JSON.parse(text)
  } catch {
    return new ApiError('unknown')
  }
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
