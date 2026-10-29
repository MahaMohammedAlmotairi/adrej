import { PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH } from '../config/company'
import { strings } from '../config/strings'

/** Same rules as the backend (8–128 characters, not trimmed). Returns an error message or undefined. */
export function passwordError(password: string): string | undefined {
  if (password.length < PASSWORD_MIN_LENGTH) return strings.register.passwordTooShort
  if (password.length > PASSWORD_MAX_LENGTH) return strings.register.passwordTooLong
  return undefined
}

export function confirmPasswordError(password: string, confirmation: string): string | undefined {
  return confirmation === password ? undefined : strings.register.passwordsDontMatch
}
