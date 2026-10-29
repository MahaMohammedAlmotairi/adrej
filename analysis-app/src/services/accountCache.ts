import type { Account } from '../types/auth'

/**
 * The signed-in account, as last returned by the backend. The mock services
 * use it to scope data to the real company; it is not persisted.
 */
let current: Account | null = null

export function setCurrentAccount(account: Account | null): void {
  current = account
}

export function getCurrentAccount(): Account | null {
  return current
}
