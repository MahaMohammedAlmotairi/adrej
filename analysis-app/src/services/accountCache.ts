import type { Account } from '../types/auth'

/**
 * The signed-in account, as last returned by the backend. The analyses service
 * reads the company id from it; it is not persisted.
 */
let current: Account | null = null

export function setCurrentAccount(account: Account | null): void {
  current = account
}

export function getCurrentAccount(): Account | null {
  return current
}
